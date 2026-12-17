"""A fake browser for the broker's tests: DevTools over --remote-debugging-io-pipes, as Chromium does.

Run as a program: python fakePipeBrowser.py --remote-debugging-io-pipes=<read>,<write> [--in-call]
It answers every command, attaches sessions, says whether a call is in progress, and exits on
Browser.close or when its pipe closes. Test.received answers with the methods it was sent so far.
"""

import json
import msvcrt
import os
import sys


def main() -> None:
    handles = next(a for a in sys.argv if a.startswith("--remote-debugging-io-pipes="))
    readHandle, writeHandle = (int(h) for h in handles.split("=", 1)[1].split(","))
    readFd = msvcrt.open_osfhandle(readHandle, os.O_RDONLY)
    writeFd = msvcrt.open_osfhandle(writeHandle, 0)
    inCall = "--in-call" in sys.argv
    received: list[str] = []
    sessions = 0
    buffer = b""
    while True:
        chunk = os.read(readFd, 65536)
        if not chunk:
            return
        buffer += chunk
        while b"\0" in buffer:
            raw, _, buffer = buffer.partition(b"\0")
            message = json.loads(raw)
            method = message.get("method", "")
            received.append(method)
            result: dict = {}
            if method == "Browser.close":
                os.write(writeFd, json.dumps({"id": message["id"], "result": {}}).encode() + b"\0")
                return
            if method == "Target.getTargets":
                result = {
                    "targetInfos": [{"targetId": "PAGE", "type": "page", "url": "https://web.whatsapp.com/"}]
                }
            elif method == "Target.attachToTarget":
                sessions += 1
                result = {"sessionId": f"S{sessions}"}
            elif method == "Runtime.evaluate":
                result = {"result": {"type": "boolean", "value": inCall}}
            elif method == "Test.received":
                result = {"methods": received[:-1]}
            elif method == "Test.event":
                os.write(writeFd, json.dumps({"method": "Test.happened", "params": {}}).encode() + b"\0")
            answer = {"id": message["id"], "result": result}
            if message.get("sessionId"):
                answer["sessionId"] = message["sessionId"]
            os.write(writeFd, json.dumps(answer).encode() + b"\0")


if __name__ == "__main__":
    main()
