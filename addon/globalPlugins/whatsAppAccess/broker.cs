// WhatsApp Access add-on
// Copyright (C) 2026 InfiArtt
// This file is covered by the GNU General Public License.
//
// The broker: a small program that holds the hidden browser's DevTools pipes, so a WhatsApp call goes on
// while NVDA restarts or reloads its add-ons. browserBroker.py compiles it, the first time it is needed,
// with the C# compiler that comes with Windows (.NET Framework 4), and starts it apart from NVDA.
//
// It starts the browser itself with --remote-debugging-pipe, as NVDA did, and offers the pipe to the
// add-on through a Windows named pipe that:
// - only the current Windows user can open (its DACL names that user alone);
// - refuses connections from other computers (PIPE_REJECT_REMOTE_CLIENTS);
// - serves one client at a time, and only a client that first presents the secret the add-on made for
//   this start, kept in the add-on's own data folder;
// - is opened under a random name, and as its first instance, so nothing else can hold that name first.
// No port is opened. It closes the browser and exits when the add-on asks, when the browser exits, when
// Windows shuts down, or when the add-on has been gone for a while and no call is in progress.
//
// Written for the compiler in .NET Framework 4 (C# 5), so no newer syntax.

using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Pipes;
using System.Runtime.InteropServices;
using System.Security.Principal;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using Microsoft.Win32.SafeHandles;

static class Broker
{
	// The ids of the broker's own DevTools commands. The add-on's are below this, so their answers never mix.
	const int OwnIdBase = 2000000000;
	// Messages larger than this are relayed without being looked into: the broker's own answers and the
	// attaching of sessions are small.
	const int InspectLimit = 256 * 1024;
	// A message from the add-on larger than this ends its connection.
	const int MaxMessageBytes = 512 * 1024 * 1024;
	const int HelloTimeoutMs = 10000;
	const string CallCheck =
		"(() => { try { const b = window.__waAccess; if (b && b.callState) { const c = b.callState();" +
		" return !!c && !c.ended; } } catch (e) {} try { return !!window.require('WAWebCallCollection')" +
		".activeCall; } catch (e) { return false; } })()";

	static readonly JavaScriptSerializer Json = CreateSerializer();
	static readonly object ClientLock = new object();
	static readonly object BrowserWriteLock = new object();
	static readonly object StopLock = new object();
	static readonly Dictionary<int, Pending> PendingCalls = new Dictionary<int, Pending>();
	// The DevTools sessions the add-on attached; detached when it goes, so the next one starts clean.
	static readonly HashSet<string> ClientSessions = new HashSet<string>();

	static string pipeName;
	static string stateFile;
	static byte[] token;
	static int graceSeconds;
	static int callCheckSeconds;
	static int ownIds = OwnIdBase;
	static NamedPipeServerStream server;
	static FileStream toBrowser;
	static FileStream fromBrowser;
	static IntPtr browserProcess = IntPtr.Zero;
	static int browserPid;
	static volatile bool clientReady;
	static volatile bool clientConnected;
	static volatile bool stopping;
	static DateTime lastClientGone = DateTime.UtcNow;

	sealed class Pending
	{
		public readonly ManualResetEvent Done = new ManualResetEvent(false);
		public Dictionary<string, object> Answer;
	}

	static JavaScriptSerializer CreateSerializer()
	{
		JavaScriptSerializer serializer = new JavaScriptSerializer();
		serializer.MaxJsonLength = int.MaxValue;
		return serializer;
	}

	[STAThread]
	static int Main()
	{
		Stream stdout = Console.OpenStandardOutput();
		try
		{
			string line = new StreamReader(Console.OpenStandardInput(), new UTF8Encoding(false)).ReadLine();
			Dictionary<string, object> config = (Dictionary<string, object>)Json.DeserializeObject(line);
			pipeName = (string)config["pipe"];
			token = Encoding.UTF8.GetBytes((string)config["token"]);
			stateFile = (string)config["stateFile"];
			graceSeconds = Convert.ToInt32(config["graceSeconds"]);
			callCheckSeconds = Convert.ToInt32(config["callCheckSeconds"]);
			server = CreateServer(pipeName);
			StartBrowser((string)config["commandLine"]);
			Dictionary<string, object> ready = new Dictionary<string, object>();
			ready["broker"] = "ready";
			ready["brokerPid"] = Process.GetCurrentProcess().Id;
			ready["browserPid"] = browserPid;
			WriteLine(stdout, Json.Serialize(ready));
		}
		catch (Exception e)
		{
			Dictionary<string, object> failed = new Dictionary<string, object>();
			failed["broker"] = "error";
			failed["detail"] = e.GetType().Name + ": " + e.Message;
			try
			{
				WriteLine(stdout, Json.Serialize(failed));
			}
			catch (Exception)
			{
			}
			KillBrowser();
			return 1;
		}
		// Nothing more goes to NVDA this way: it may be gone long before the broker.
		stdout.Close();
		Thread reader = new Thread(ReadBrowser);
		reader.IsBackground = true;
		reader.Start();
		Thread watchdog = new Thread(Watch);
		watchdog.IsBackground = true;
		watchdog.Start();
		Serve();
		// Serve ends only once Stop() has begun; it closes the browser and ends the program itself.
		Thread.Sleep(Timeout.Infinite);
		return 0;
	}

	static void WriteLine(Stream stream, string text)
	{
		byte[] data = Encoding.UTF8.GetBytes(text + "\n");
		stream.Write(data, 0, data.Length);
		stream.Flush();
	}

	// The named pipe -------------------------------------------------------------------------------------

	static NamedPipeServerStream CreateServer(string name)
	{
		string user = WindowsIdentity.GetCurrent().User.Value;
		IntPtr descriptor;
		uint descriptorSize;
		// Protected: nothing is inherited, and only this user is allowed in.
		if (!Native.ConvertStringSecurityDescriptorToSecurityDescriptorW(
			"D:P(A;;GA;;;" + user + ")", 1, out descriptor, out descriptorSize))
		{
			throw new IOException("Security descriptor: error " + Marshal.GetLastWin32Error());
		}
		try
		{
			Native.SECURITY_ATTRIBUTES attributes = new Native.SECURITY_ATTRIBUTES();
			attributes.nLength = Marshal.SizeOf(attributes);
			attributes.lpSecurityDescriptor = descriptor;
			attributes.bInheritHandle = false;
			SafePipeHandle handle = Native.CreateNamedPipeW(
				@"\\.\pipe\" + name,
				Native.PIPE_ACCESS_DUPLEX | Native.FILE_FLAG_FIRST_PIPE_INSTANCE | Native.FILE_FLAG_OVERLAPPED,
				Native.PIPE_TYPE_BYTE | Native.PIPE_READMODE_BYTE | Native.PIPE_WAIT | Native.PIPE_REJECT_REMOTE_CLIENTS,
				1,
				65536,
				65536,
				0,
				ref attributes);
			if (handle.IsInvalid)
			{
				throw new IOException("Named pipe: error " + Marshal.GetLastWin32Error());
			}
			return new NamedPipeServerStream(PipeDirection.InOut, true, false, handle);
		}
		finally
		{
			Native.LocalFree(descriptor);
		}
	}

	static void Serve()
	{
		while (!stopping)
		{
			try
			{
				server.WaitForConnection();
			}
			catch (Exception)
			{
				if (stopping)
				{
					return;
				}
				// A client that left before it was taken: free the pipe for the next one.
				TryDisconnect();
				Thread.Sleep(100);
				continue;
			}
			clientConnected = true;
			try
			{
				ServeClient();
			}
			catch (Exception)
			{
				// The client went; the browser stays.
			}
			lock (ClientLock)
			{
				clientReady = false;
			}
			if (stopping)
			{
				return;
			}
			DetachClientSessions();
			lastClientGone = DateTime.UtcNow;
			clientConnected = false;
			TryDisconnect();
		}
	}

	static void TryDisconnect()
	{
		try
		{
			server.Disconnect();
		}
		catch (Exception)
		{
		}
	}

	static void ServeClient()
	{
		bool greeted = false;
		// A client that says nothing must not hold the only pipe.
		Timer helloTimer = new Timer(delegate { if (!clientReady) TryDisconnect(); }, null, HelloTimeoutMs, Timeout.Infinite);
		try
		{
			byte[] buffer = new byte[65536];
			MemoryStream message = new MemoryStream();
			while (!stopping)
			{
				int count = server.Read(buffer, 0, buffer.Length);
				if (count <= 0)
				{
					return;
				}
				int start = 0;
				for (int i = 0; i < count; i++)
				{
					if (buffer[i] != 0)
					{
						continue;
					}
					message.Write(buffer, start, i - start);
					start = i + 1;
					byte[] whole = message.ToArray();
					message.SetLength(0);
					if (!greeted)
					{
						if (!Greet(whole))
						{
							return;
						}
						greeted = true;
						helloTimer.Dispose();
					}
					else if (!FromClient(whole))
					{
						return;
					}
				}
				message.Write(buffer, start, count - start);
				if (message.Length > MaxMessageBytes)
				{
					return;
				}
			}
		}
		finally
		{
			helloTimer.Dispose();
		}
	}

	// The client's first message: {"broker": "hello", "token": "..."}. Answered with who runs the browser.
	static bool Greet(byte[] message)
	{
		if (message.Length > 4096)
		{
			return false;
		}
		Dictionary<string, object> hello;
		try
		{
			hello = Json.DeserializeObject(Encoding.UTF8.GetString(message)) as Dictionary<string, object>;
		}
		catch (Exception)
		{
			return false;
		}
		object kind, given;
		if (hello == null || !hello.TryGetValue("broker", out kind) || !"hello".Equals(kind)
			|| !hello.TryGetValue("token", out given) || !(given is string)
			|| !SameBytes(Encoding.UTF8.GetBytes((string)given), token))
		{
			return false;
		}
		Dictionary<string, object> welcome = new Dictionary<string, object>();
		welcome["broker"] = "welcome";
		welcome["brokerPid"] = Process.GetCurrentProcess().Id;
		welcome["browserPid"] = browserPid;
		byte[] data = Encoding.UTF8.GetBytes(Json.Serialize(welcome));
		lock (ClientLock)
		{
			server.Write(data, 0, data.Length);
			server.WriteByte(0);
			server.Flush();
			clientReady = true;
		}
		return true;
	}

	// Compares in a time that does not depend on where the two differ.
	static bool SameBytes(byte[] a, byte[] b)
	{
		int difference = a.Length ^ b.Length;
		for (int i = 0; i < Math.Min(a.Length, b.Length); i++)
		{
			difference |= a[i] ^ b[i];
		}
		return difference == 0 && a.Length > 0;
	}

	// A message from the add-on: a DevTools command for the browser, or {"broker": ...} for the broker.
	static bool FromClient(byte[] message)
	{
		if (message.Length < 4096 && StartsWith(message, "{\"broker\""))
		{
			Dictionary<string, object> command = null;
			try
			{
				command = Json.DeserializeObject(Encoding.UTF8.GetString(message)) as Dictionary<string, object>;
			}
			catch (Exception)
			{
			}
			if (command != null && "shutdown".Equals(command["broker"]))
			{
				new Thread(delegate() { Stop(); }).Start();
				return false;
			}
			return true;
		}
		try
		{
			ToBrowser(message);
		}
		catch (Exception)
		{
			new Thread(delegate() { Stop(); }).Start();
			return false;
		}
		return true;
	}

	static bool StartsWith(byte[] data, string prefix)
	{
		if (data.Length < prefix.Length)
		{
			return false;
		}
		for (int i = 0; i < prefix.Length; i++)
		{
			if (data[i] != prefix[i])
			{
				return false;
			}
		}
		return true;
	}

	static void ToClient(byte[] message)
	{
		lock (ClientLock)
		{
			if (!clientReady)
			{
				return;
			}
			try
			{
				server.Write(message, 0, message.Length);
				server.WriteByte(0);
				server.Flush();
			}
			catch (Exception)
			{
				clientReady = false;
				TryDisconnect();
			}
		}
	}

	// The browser ---------------------------------------------------------------------------------------

	static void StartBrowser(string commandLine)
	{
		Native.SECURITY_ATTRIBUTES inheritable = new Native.SECURITY_ATTRIBUTES();
		inheritable.nLength = Marshal.SizeOf(inheritable);
		inheritable.bInheritHandle = true;
		SafeFileHandle childRead, ourWrite, ourRead, childWrite;
		if (!Native.CreatePipe(out childRead, out ourWrite, ref inheritable, 0)
			|| !Native.CreatePipe(out ourRead, out childWrite, ref inheritable, 0))
		{
			throw new IOException("Pipe: error " + Marshal.GetLastWin32Error());
		}
		Native.SetHandleInformation(ourWrite, Native.HANDLE_FLAG_INHERIT, 0);
		Native.SetHandleInformation(ourRead, Native.HANDLE_FLAG_INHERIT, 0);
		SafeFileHandle nul = Native.CreateFileW(
			"NUL", Native.GENERIC_READ | Native.GENERIC_WRITE, 3, ref inheritable, Native.OPEN_EXISTING, 0, IntPtr.Zero);
		IntPtr[] handles = new IntPtr[] { childRead.DangerousGetHandle(), childWrite.DangerousGetHandle(), nul.DangerousGetHandle() };
		string line = commandLine.Replace(
			"__WA_PIPES__", handles[0].ToInt64().ToString() + "," + handles[1].ToInt64().ToString());
		IntPtr listSize = IntPtr.Zero;
		Native.InitializeProcThreadAttributeList(IntPtr.Zero, 1, 0, ref listSize);
		IntPtr list = Marshal.AllocHGlobal(listSize);
		IntPtr handleArray = Marshal.AllocHGlobal(IntPtr.Size * handles.Length);
		try
		{
			Marshal.Copy(handles, 0, handleArray, handles.Length);
			if (!Native.InitializeProcThreadAttributeList(list, 1, 0, ref listSize)
				|| !Native.UpdateProcThreadAttribute(list, 0, (IntPtr)Native.PROC_THREAD_ATTRIBUTE_HANDLE_LIST,
					handleArray, (IntPtr)(IntPtr.Size * handles.Length), IntPtr.Zero, IntPtr.Zero))
			{
				throw new IOException("Attribute list: error " + Marshal.GetLastWin32Error());
			}
			Native.STARTUPINFOEX info = new Native.STARTUPINFOEX();
			info.StartupInfo.cb = Marshal.SizeOf(info);
			info.StartupInfo.dwFlags = Native.STARTF_USESTDHANDLES;
			info.StartupInfo.hStdInput = handles[2];
			info.StartupInfo.hStdOutput = handles[2];
			info.StartupInfo.hStdError = handles[2];
			info.lpAttributeList = list;
			Native.PROCESS_INFORMATION process;
			// Only the two pipe ends and NUL reach the browser.
			if (!Native.CreateProcessW(null, new StringBuilder(line), IntPtr.Zero, IntPtr.Zero, true,
				Native.EXTENDED_STARTUPINFO_PRESENT | Native.CREATE_NO_WINDOW, IntPtr.Zero, null, ref info, out process))
			{
				throw new IOException("Starting the browser: error " + Marshal.GetLastWin32Error());
			}
			Native.CloseHandle(process.hThread);
			browserProcess = process.hProcess;
			browserPid = process.dwProcessId;
		}
		finally
		{
			Native.DeleteProcThreadAttributeList(list);
			Marshal.FreeHGlobal(list);
			Marshal.FreeHGlobal(handleArray);
			// Our copies of the browser's ends: its exit shows as the end of the pipe.
			childRead.Close();
			childWrite.Close();
			nul.Close();
		}
		toBrowser = new FileStream(ourWrite, FileAccess.Write, 65536, false);
		fromBrowser = new FileStream(ourRead, FileAccess.Read, 65536, false);
	}

	static void ToBrowser(byte[] message)
	{
		lock (BrowserWriteLock)
		{
			toBrowser.Write(message, 0, message.Length);
			toBrowser.WriteByte(0);
			toBrowser.Flush();
		}
	}

	static void ReadBrowser()
	{
		byte[] buffer = new byte[65536];
		MemoryStream message = new MemoryStream();
		try
		{
			while (true)
			{
				int count = fromBrowser.Read(buffer, 0, buffer.Length);
				if (count <= 0)
				{
					break;
				}
				int start = 0;
				for (int i = 0; i < count; i++)
				{
					if (buffer[i] != 0)
					{
						continue;
					}
					message.Write(buffer, start, i - start);
					start = i + 1;
					byte[] whole = message.ToArray();
					message.SetLength(0);
					if (!FromBrowser(whole))
					{
						ToClient(whole);
					}
				}
				message.Write(buffer, start, count - start);
			}
		}
		catch (Exception)
		{
		}
		// The browser exited: there is nothing left to keep.
		Stop();
	}

	// Looks into a small message from the browser. Returns true when it answers the broker's own command.
	static bool FromBrowser(byte[] message)
	{
		try
		{
			return Inspect(message);
		}
		catch (Exception)
		{
			// Whatever it is, it goes to the add-on as it is.
			return false;
		}
	}

	static bool Inspect(byte[] message)
	{
		if (message.Length > InspectLimit)
		{
			return false;
		}
		Dictionary<string, object> parsed;
		try
		{
			parsed = Json.DeserializeObject(Encoding.UTF8.GetString(message)) as Dictionary<string, object>;
		}
		catch (Exception)
		{
			return false;
		}
		if (parsed == null)
		{
			return false;
		}
		object id;
		if (parsed.TryGetValue("id", out id) && IsNumber(id) && Convert.ToDecimal(id) >= OwnIdBase)
		{
			Pending pending = null;
			lock (PendingCalls)
			{
				if (Convert.ToDecimal(id) <= int.MaxValue)
				{
					PendingCalls.TryGetValue(Convert.ToInt32(id), out pending);
				}
			}
			if (pending != null)
			{
				pending.Answer = parsed;
				pending.Done.Set();
			}
			return true;
		}
		object method, result;
		string session = null;
		parsed.TryGetValue("method", out method);
		if (id != null && parsed.TryGetValue("result", out result) && result is Dictionary<string, object>
			&& !parsed.ContainsKey("sessionId"))
		{
			// The answer to Target.attachToTarget.
			session = StringIn((Dictionary<string, object>)result, "sessionId");
			if (session != null)
			{
				lock (ClientSessions)
				{
					ClientSessions.Add(session);
				}
			}
		}
		else if ("Target.attachedToTarget".Equals(method) || "Target.detachedFromTarget".Equals(method))
		{
			object parameters;
			if (parsed.TryGetValue("params", out parameters) && parameters is Dictionary<string, object>)
			{
				session = StringIn((Dictionary<string, object>)parameters, "sessionId");
			}
			if (session != null && !parsed.ContainsKey("sessionId"))
			{
				lock (ClientSessions)
				{
					if ("Target.attachedToTarget".Equals(method))
					{
						ClientSessions.Add(session);
					}
					else
					{
						ClientSessions.Remove(session);
					}
				}
			}
		}
		return false;
	}

	static bool IsNumber(object value)
	{
		return value is int || value is long || value is decimal || value is double;
	}

	static string StringIn(Dictionary<string, object> values, string key)
	{
		object value;
		return values.TryGetValue(key, out value) ? value as string : null;
	}

	// A DevTools command of the broker's own. Throws when it fails or does not answer in time.
	static Dictionary<string, object> Call(string method, Dictionary<string, object> parameters, string session, int timeoutMs)
	{
		int id = Interlocked.Increment(ref ownIds);
		Pending pending = new Pending();
		lock (PendingCalls)
		{
			PendingCalls[id] = pending;
		}
		try
		{
			Dictionary<string, object> command = new Dictionary<string, object>();
			command["id"] = id;
			command["method"] = method;
			command["params"] = parameters ?? new Dictionary<string, object>();
			if (session != null)
			{
				command["sessionId"] = session;
			}
			ToBrowser(Encoding.UTF8.GetBytes(Json.Serialize(command)));
			if (!pending.Done.WaitOne(timeoutMs))
			{
				throw new TimeoutException(method);
			}
			object result;
			if (pending.Answer.ContainsKey("error") || !pending.Answer.TryGetValue("result", out result))
			{
				throw new IOException(method + " failed");
			}
			return result as Dictionary<string, object> ?? new Dictionary<string, object>();
		}
		finally
		{
			lock (PendingCalls)
			{
				PendingCalls.Remove(id);
			}
		}
	}

	// The add-on went: let go of what it attached, so its scripts and events do not pile up in the page.
	static void DetachClientSessions()
	{
		List<string> sessions;
		lock (ClientSessions)
		{
			sessions = new List<string>(ClientSessions);
			ClientSessions.Clear();
		}
		foreach (string session in sessions)
		{
			try
			{
				Dictionary<string, object> parameters = new Dictionary<string, object>();
				parameters["sessionId"] = session;
				Call("Target.detachFromTarget", parameters, null, 5000);
			}
			catch (Exception)
			{
				// Already detached, as when its tab closed.
			}
		}
	}

	// Whether a call is ringing or in progress in WhatsApp's tab; null when that could not be found out.
	static bool? CallInProgress()
	{
		try
		{
			string target = null;
			Dictionary<string, object> targets = Call("Target.getTargets", null, null, 5000);
			object infos;
			if (targets.TryGetValue("targetInfos", out infos) && infos is IEnumerable)
			{
				foreach (object item in (IEnumerable)infos)
				{
					Dictionary<string, object> info = item as Dictionary<string, object>;
					if (info != null && "page".Equals(StringIn(info, "type"))
						&& (StringIn(info, "url") ?? "").StartsWith("https://web.whatsapp.com/"))
					{
						target = StringIn(info, "targetId");
						break;
					}
				}
			}
			if (target == null)
			{
				return false;
			}
			Dictionary<string, object> attach = new Dictionary<string, object>();
			attach["targetId"] = target;
			attach["flatten"] = true;
			string session = StringIn(Call("Target.attachToTarget", attach, null, 5000), "sessionId");
			try
			{
				Dictionary<string, object> evaluate = new Dictionary<string, object>();
				evaluate["expression"] = CallCheck;
				evaluate["returnByValue"] = true;
				Dictionary<string, object> answer = Call("Runtime.evaluate", evaluate, session, 10000);
				object value = null;
				object remote;
				if (answer.TryGetValue("result", out remote) && remote is Dictionary<string, object>)
				{
					((Dictionary<string, object>)remote).TryGetValue("value", out value);
				}
				return value is bool && (bool)value;
			}
			finally
			{
				Dictionary<string, object> detach = new Dictionary<string, object>();
				detach["sessionId"] = session;
				try
				{
					Call("Target.detachFromTarget", detach, null, 5000);
				}
				catch (Exception)
				{
				}
			}
		}
		catch (Exception)
		{
			return null;
		}
	}

	// Watching ------------------------------------------------------------------------------------------

	static void Watch()
	{
		DateTime nextCallCheck = DateTime.MinValue;
		int unknown = 0;
		while (!stopping)
		{
			Thread.Sleep(1000);
			if (Native.GetSystemMetrics(Native.SM_SHUTTINGDOWN) != 0)
			{
				Stop();
				return;
			}
			if (Native.WaitForSingleObject(browserProcess, 0) == 0)
			{
				Stop();
				return;
			}
			if (clientConnected || DateTime.UtcNow - lastClientGone < TimeSpan.FromSeconds(graceSeconds))
			{
				nextCallCheck = DateTime.MinValue;
				unknown = 0;
				continue;
			}
			if (DateTime.UtcNow < nextCallCheck)
			{
				continue;
			}
			// The add-on has not come back. A call goes on without it; anything else waits for it no longer.
			bool? inCall = CallInProgress();
			if (inCall == false || (inCall == null && ++unknown >= 3))
			{
				if (!clientConnected)
				{
					Stop();
					return;
				}
			}
			if (inCall == true)
			{
				unknown = 0;
			}
			nextCallCheck = DateTime.UtcNow.AddSeconds(callCheckSeconds);
		}
	}

	// Closes the browser and exits.
	static void Stop()
	{
		lock (StopLock)
		{
			if (stopping)
			{
				return;
			}
			stopping = true;
		}
		if (Native.WaitForSingleObject(browserProcess, 0) != 0)
		{
			try
			{
				Call("Browser.close", null, null, 3000);
			}
			catch (Exception)
			{
			}
		}
		try
		{
			toBrowser.Close();
		}
		catch (Exception)
		{
		}
		// Brave sometimes stays after its pipe closed, even after Browser.close. On a busy or slow computer any
		// browser may need long to write everything down, and WhatsApp's login is among it.
		if (Native.WaitForSingleObject(browserProcess, 12000) != 0)
		{
			KillBrowser();
		}
		lock (ClientLock)
		{
			clientReady = false;
			try
			{
				server.Dispose();
			}
			catch (Exception)
			{
			}
		}
		ForgetState();
		Environment.Exit(0);
	}

	static void KillBrowser()
	{
		if (browserProcess == IntPtr.Zero || Native.WaitForSingleObject(browserProcess, 0) == 0)
		{
			return;
		}
		try
		{
			ProcessStartInfo start = new ProcessStartInfo(
				Path.Combine(Environment.SystemDirectory, "taskkill.exe"), "/F /T /PID " + browserPid);
			start.CreateNoWindow = true;
			start.UseShellExecute = false;
			using (Process taskkill = Process.Start(start))
			{
				taskkill.WaitForExit(15000);
			}
		}
		catch (Exception)
		{
		}
		if (Native.WaitForSingleObject(browserProcess, 3000) != 0)
		{
			Native.TerminateProcess(browserProcess, 1);
		}
	}

	// The add-on's note of this broker goes with it, unless a newer broker wrote its own meanwhile.
	static void ForgetState()
	{
		try
		{
			if (File.Exists(stateFile) && File.ReadAllText(stateFile).Contains("\"" + pipeName + "\""))
			{
				File.Delete(stateFile);
			}
		}
		catch (Exception)
		{
		}
	}
}

static class Native
{
	public const uint PIPE_ACCESS_DUPLEX = 0x3;
	public const uint FILE_FLAG_FIRST_PIPE_INSTANCE = 0x80000;
	public const uint FILE_FLAG_OVERLAPPED = 0x40000000;
	public const uint PIPE_TYPE_BYTE = 0x0;
	public const uint PIPE_READMODE_BYTE = 0x0;
	public const uint PIPE_WAIT = 0x0;
	public const uint PIPE_REJECT_REMOTE_CLIENTS = 0x8;
	public const uint HANDLE_FLAG_INHERIT = 0x1;
	public const uint GENERIC_READ = 0x80000000;
	public const uint GENERIC_WRITE = 0x40000000;
	public const uint OPEN_EXISTING = 3;
	public const int STARTF_USESTDHANDLES = 0x100;
	public const uint EXTENDED_STARTUPINFO_PRESENT = 0x80000;
	public const uint CREATE_NO_WINDOW = 0x08000000;
	public const int PROC_THREAD_ATTRIBUTE_HANDLE_LIST = 0x20002;
	public const int SM_SHUTTINGDOWN = 0x2000;

	[StructLayout(LayoutKind.Sequential)]
	public struct SECURITY_ATTRIBUTES
	{
		public int nLength;
		public IntPtr lpSecurityDescriptor;
		public bool bInheritHandle;
	}

	[StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
	public struct STARTUPINFO
	{
		public int cb;
		public string lpReserved;
		public string lpDesktop;
		public string lpTitle;
		public int dwX;
		public int dwY;
		public int dwXSize;
		public int dwYSize;
		public int dwXCountChars;
		public int dwYCountChars;
		public int dwFillAttribute;
		public int dwFlags;
		public short wShowWindow;
		public short cbReserved2;
		public IntPtr lpReserved2;
		public IntPtr hStdInput;
		public IntPtr hStdOutput;
		public IntPtr hStdError;
	}

	[StructLayout(LayoutKind.Sequential)]
	public struct STARTUPINFOEX
	{
		public STARTUPINFO StartupInfo;
		public IntPtr lpAttributeList;
	}

	[StructLayout(LayoutKind.Sequential)]
	public struct PROCESS_INFORMATION
	{
		public IntPtr hProcess;
		public IntPtr hThread;
		public int dwProcessId;
		public int dwThreadId;
	}

	[DllImport("advapi32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
	public static extern bool ConvertStringSecurityDescriptorToSecurityDescriptorW(
		string sddl, uint revision, out IntPtr descriptor, out uint size);

	[DllImport("kernel32.dll")]
	public static extern IntPtr LocalFree(IntPtr memory);

	[DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
	public static extern SafePipeHandle CreateNamedPipeW(
		string name, uint openMode, uint pipeMode, uint maxInstances, uint outBufferSize, uint inBufferSize,
		uint defaultTimeout, ref SECURITY_ATTRIBUTES attributes);

	[DllImport("kernel32.dll", SetLastError = true)]
	public static extern bool CreatePipe(
		out SafeFileHandle read, out SafeFileHandle write, ref SECURITY_ATTRIBUTES attributes, int size);

	[DllImport("kernel32.dll", SetLastError = true)]
	public static extern bool SetHandleInformation(SafeHandle handle, uint mask, uint flags);

	[DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
	public static extern SafeFileHandle CreateFileW(
		string name, uint access, uint share, ref SECURITY_ATTRIBUTES attributes, uint disposition, uint flags,
		IntPtr template);

	[DllImport("kernel32.dll", SetLastError = true)]
	public static extern bool InitializeProcThreadAttributeList(IntPtr list, int count, int flags, ref IntPtr size);

	[DllImport("kernel32.dll", SetLastError = true)]
	public static extern bool UpdateProcThreadAttribute(
		IntPtr list, uint flags, IntPtr attribute, IntPtr value, IntPtr size, IntPtr previous, IntPtr returnSize);

	[DllImport("kernel32.dll")]
	public static extern void DeleteProcThreadAttributeList(IntPtr list);

	[DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
	public static extern bool CreateProcessW(
		string application, StringBuilder commandLine, IntPtr processAttributes, IntPtr threadAttributes,
		bool inheritHandles, uint creationFlags, IntPtr environment, string currentDirectory,
		ref STARTUPINFOEX startupInfo, out PROCESS_INFORMATION processInformation);

	[DllImport("kernel32.dll")]
	public static extern bool CloseHandle(IntPtr handle);

	[DllImport("kernel32.dll")]
	public static extern uint WaitForSingleObject(IntPtr handle, uint milliseconds);

	[DllImport("kernel32.dll")]
	public static extern bool TerminateProcess(IntPtr process, uint exitCode);

	[DllImport("user32.dll")]
	public static extern int GetSystemMetrics(int index);
}
