# WhatsApp Access

WhatsApp Access membawa WhatsApp Anda ke jendela sederhana yang dibuat untuk pembaca layar NVDA:
chat, voice note, status, panggilan, saluran, komunitas, dan pengaturan, semuanya dengan keyboard,
dengan ucapan yang jelas dan suara-suara kecil. WhatsApp Web berjalan tersembunyi di belakang, jadi
Anda tidak perlu menjelajahi halaman webnya sama sekali.

Ini cara lain melihat dan memakai WhatsApp Anda sendiri, bukan bot. Add-on hanya mengirim apa yang
Anda tulis, rekam, atau pilih, saat Anda memilih mengirimnya. Add-on tidak pernah menjawab atau
mengirim apa pun sendiri.

## Yang Anda perlukan

- Windows 10 atau 11, dan NVDA 2025.1 atau lebih baru. Keduanya bisa: NVDA 2025 masih 32-bit, dan NVDA 64-bit mulai versi 2026.1.
- Salah satu browser ini terpasang, versi 120 atau lebih baru: Brave, Google Chrome, Chromium,
  Vivaldi, Opera, atau Microsoft Edge. Anda tidak perlu memakainya sendiri; add-on hanya meminjamnya.
- WhatsApp di ponsel Anda, untuk menautkan komputer ini sekali, seperti WhatsApp Web.

## Memasang

1. Buka [halaman Rilis](https://github.com/InfiArtt/whatsapp-access/releases/latest) dan unduh file
   yang berakhiran `.nvda-addon`.
2. Buka file itu, misalnya dengan menekan Enter padanya di File Explorer. NVDA menanyakan apakah
   add-on akan dipasang: pilih Ya.
3. Mulai ulang NVDA saat diminta.

Versi baru datang dengan cara yang sama, sendiri: lihat [Pembaruan](#pembaruan).

## Pertama kali

Tekan **NVDA+Shift+W**. Add-on menanyakan cara menjangkau WhatsApp:

- **Browser tersembunyi milik add-on** (disarankan). WhatsApp Web berjalan tanpa jendela, dengan
  profilnya sendiri, jadi browser Anda dan tab-tabnya tidak pernah disentuh. Ia bisa menyala bersama
  NVDA, jadi pesan baru dan panggilan sampai kapan saja. Ia memakai sekitar 1 GB memori, sebanyak WhatsApp Web di
  tab browser.
- **WhatsApp Web di browser Anda sendiri**, kalau Anda memang membukanya di sana. Lihat
  [Memakai browser Anda sendiri](#memakai-browser-anda-sendiri).

Lalu tautkan ke ponsel Anda, sekali:

1. Ketik nomor telepon Anda dengan kode negaranya, misalnya +62 812 3456 7890, lalu tekan Enter.
2. Add-on membacakan kode 8 karakter huruf demi huruf, dan menampilkannya dengan tombol Salin.
3. Di ponsel, buka WhatsApp, lalu Setelan, Perangkat tertaut, Tautkan perangkat, dan pilih
   **Tautkan dengan nomor telepon saja**. Ketik kodenya. Ponsel Anda mungkin juga menampilkan
   notifikasi yang memintanya.
4. Begitu ponsel menerimanya, add-on mengucapkan "Tertaut" dan membuka chat Anda.

Tautannya tetap. Menutup jendela, memulai ulang NVDA, atau memulai ulang Windows tidak membuat Anda
keluar. Anda menautkan lagi hanya kalau Anda memutus tautan komputer ini, mengeluarkannya di ponsel,
atau tidak memakai WhatsApp di ponsel sekitar 14 hari, seperti semua perangkat tertaut.

## Tombol yang paling sering dipakai

| Tombol | Di mana | Fungsinya |
|---|---|---|
| NVDA+Shift+W | Di mana saja | Membuka jendela WhatsApp. |
| Enter | Daftar chat | Membuka chat. |
| Alt+E | Di chat | Ke **Ketik pesan**; Enter mengirim. |
| Alt+1 | Di mana saja di jendela | Pesan-pesan di chat yang terbuka. |
| Alt+2 | Di mana saja di jendela | Pesan pertama yang belum dibaca di chat yang terbuka. |
| Alt+3 | Di mana saja di jendela | Daftar chat; chat yang terbuka tetap terbuka. |
| Alt+4 | Di mana saja di jendela | Pesan yang disematkan di chat yang terbuka. |
| Ctrl+R | Di chat | Merekam voice note; Ctrl+Shift+R mengirimnya. |
| Applications | Di pesan atau chat | Menunya: balas, reaksi, teruskan, hapus, dan lainnya. |
| Alt+T | Di chat | Mendengar apakah orangnya online atau kapan terakhir dilihat. |
| Ctrl+Tab | Di chat | Chat berikutnya di daftar; Ctrl+Shift+Tab yang sebelumnya. |
| Panah atas | Kotak pesan kosong | Mengedit pesan terakhir Anda, seperti di WhatsApp: Enter menyimpan, Escape membatalkan. |
| Ctrl+1 sampai Ctrl+8 | Jendela | Chat, Status, Panggilan, Diarsipkan, Berbintang, Saluran, Komunitas, Pengaturan. |
| NVDA+Alt+A | Di mana saja | Mengangkat panggilan, atau kembali ke jendela panggilan. |
| NVDA+Alt+H | Di mana saja | Menolak panggilan, atau mengakhirinya. |
| NVDA+Alt+M | Di mana saja | Mematikan atau menyalakan mikrofon saat panggilan. |
| NVDA+Ctrl+Tab | Jendela | Pindah ke jendela Telegram Access, dan kembali. Di tempat lain tombol ini bekerja seperti biasa. |
| NVDA+Alt+Backspace | Di mana saja | Menutup WhatsApp sepenuhnya, setelah menjelaskan artinya: tidak ada pesan atau panggilan sampai dibuka lagi. |
| Ctrl+/ | Jendela | Semua pintasan keyboard, per bagian. |
| Escape | Jendela | Menutup chat yang terbuka, atau menutup jendela. WhatsApp tetap berjalan. |
| Ctrl+W | Jendela | Menutup chat yang terbuka. Daftar chat tetap ada di sampingnya. |

Kalau Telegram Access juga terpasang, NVDA+Alt+A, H, dan M bekerja untuk add-on yang sedang ada panggilan.

Lima tombol yang bekerja di mana saja (NVDA+Shift+W, NVDA+Alt+A, NVDA+Alt+H, NVDA+Alt+M, dan
NVDA+Alt+Backspace) bisa diganti di dialog Input Gestures NVDA, kategori WhatsApp Access. Tombol di dalam jendela WhatsApp tidak
bisa diganti.

## Jendela

Jendela punya bagian, seperti bilah samping WhatsApp: **Chat** (Ctrl+1), **Status** (Ctrl+2),
**Panggilan** (Ctrl+3), **Diarsipkan** (Ctrl+4), **Berbintang** (Ctrl+5), **Saluran** (Ctrl+6),
**Komunitas** (Ctrl+7), dan **Pengaturan** (Ctrl+8). Ctrl+Tab dan Ctrl+Shift+Tab pindah ke bagian
berikutnya dan sebelumnya; di dalam chat, keduanya pindah ke chat berikutnya dan sebelumnya. Bagian ini bukan tab: tekan Tab melewati kontrol sebuah bagian untuk
sampai ke daftar **Bagian**, yang menyebut bagian mana yang sedang dibuka; pilih yang lain dengan
panah lalu tekan Enter.

Seperti WhatsApp di komputer, chat yang dibuka ada di samping daftar chat, dan daftar chat tetap ada.
Tab berjalan di dalam chat, dari nama dan tombolnya ke pesan, kotak pesan, dan tombol voice note,
lalu lanjut ke daftar chat. **Escape** atau **Ctrl+W** menutup chat. Selama chat terbuka, judul
jendela adalah namanya, misalnya "Budi - WhatsApp".

Selama jendela ada di depan, Anda online bagi kontak Anda, seperti di WhatsApp Web. Saat Anda pindah
ke program lain atau menutup jendela, Anda offline lagi; WhatsApp tetap berjalan di belakang untuk
pesan baru dan panggilan.

### Chat

- Ketik di **Cari chat** (Alt+S) untuk mencari chat menurut nama. Alt+Shift+1 sampai Alt+Shift+4
  menampilkan semua chat, chat belum dibaca, grup, atau favorit.
- Setiap chat di daftar (Alt+C) menyebut namanya, berapa pesan yang belum dibaca, apakah
  disematkan atau dibisukan, apakah pesannya sementara, apakah ada panggilan grup yang sedang
  berlangsung, dan pesan terakhir. Pesan yang mulai Anda tulis disimpan sebagai draf, dan daftar
  menyebutnya.
- **Enter** membuka chat. **Alt+U** memilih chat berikutnya yang punya pesan belum dibaca.
- Tombol Applications membuka menu chat: notifikasi untuk chat ini, arsipkan, bisukan, sematkan,
  tandai sudah atau belum dibaca. **Delete** menghapus chat setelah bertanya.
- **Ctrl+N** memulai chat: ketik nama kontak, atau nomor telepon apa pun dengan kode negaranya. Nomor
  yang bukan milik kontak mana pun muncul paling atas sebagai "bukan kontak", untuk mengirim pesan tanpa
  menyimpannya, seperti di WhatsApp. **Ctrl+Shift+N** membuat grup baru. **Ctrl+Shift+F** mencari pesan
  di semua chat.
- **Kontak baru**, di menu tombol **Baru** (Alt+B) dan di dialog Chat baru, menyimpan orang yang memakai
  WhatsApp sebagai kontak: nama depan, nama belakang, dan nomor telepon, juga di ponsel Anda kecuali
  Anda menghapus centangnya. Setelah itu chat dengannya terbuka.
- Tombol **Opsi** di bawah daftar chat (Alt+O) berisi **Buka link WhatsApp**, untuk link undangan
  grup, channel, atau link wa.me (link yang sudah Anda salin langsung terisi), dan **Tandai semua
  sudah dibaca**.

### Sebuah chat

- Di bagian atas ada nama chat, dengan apa yang ditampilkan WhatsApp di bawahnya: online, terakhir
  dilihat, atau pesan sementara. Saat seseorang mulai mengetik atau merekam, NVDA mengucapkannya; di
  grup, NVDA menyebut siapa. Tekan namanya untuk info kontak atau grup.
- **Info kontak** juga punya tombol untuk mengirim pesan, menelepon, dan menyimpan seseorang sebagai kontak
  atau mengganti namanya. **Opsi lainnya** di sana menyalin nama, nomor, atau nama penggunanya, menampilkan
  media, membisukan, memblokir, dan lainnya, dan Enter pada grup yang sama membukanya. Info ini juga ada di
  menu chat di daftar chat.
- Di sebelah nama ada **Panggilan suara** (Ctrl+Shift+C) dan **Opsi lainnya**. Dari daftar pesan,
  Shift+Tab sampai ke Opsi lainnya, lalu Panggilan suara, lalu nama.
- Daftar **Pesan** (Alt+M) dimulai di tempat Anda berhenti membaca, di pesan pertama yang belum
  dibaca, atau di pesan terbaru. Setiap pesan menyebut pengirimnya ("Anda" untuk pesan Anda), isinya,
  pesan yang dibalasnya, reaksinya, waktunya, dan untuk pesan Anda, apakah sudah terkirim dan dibaca.
  Panah atas di pesan pertama memuat pesan yang lebih lama. Membuka chat menandainya sudah dibaca.
- **Cari di chat** (Ctrl+F, atau Shift+Tab dari daftar pesan) menemukan pesan sambil Anda mengetik, di
  isinya, keterangannya, dan nama berkasnya. **Tampilkan** di sebelahnya hanya menyisakan foto, video,
  pesan suara dan audio, dokumen, tautan, atau polling, termasuk yang lebih lama. Hasilnya tercantum di
  bawahnya, yang terbaru dulu: Enter menuju pesan itu di chat. Enter di kotak pencarian juga mencari
  teks itu di pesan yang lebih lama. Escape mengakhiri pencarian.
- Apa yang terjadi di grup juga ada di antara pesannya, seperti "Anas menambahkan Qisti" atau "Budi bergabung
  ke grup". Di grup yang sedang terbuka, itu juga langsung dibacakan; di pengaturan bisa dimatikan, atau
  dinyalakan untuk semua grup. Foto dan video
  sekali lihat menyebut agar dibuka di ponsel, karena WhatsApp Web tidak bisa membukanya.

**Opsi lainnya** berisi apa yang ada di menu chat dan info chat WhatsApp:

- info kontak atau grup, cari di chat (Ctrl+F), pilih pesan;
- pesan yang disematkan, pesan terjadwal, media, tautan, dan dokumen, dan di grup sebutan yang belum dibaca
  (Ctrl+Shift+M);
- di grup, memulai panggilan suara grup atau bergabung ke panggilan yang sedang berlangsung;
- notifikasi untuk chat ini, arsipkan, bisukan, sematkan, tandai sudah atau belum dibaca, favorit
  (kalau akun Anda punya), dan pesan sementara (mati, 24 jam, 7 hari, 90 hari);
- di grup, **Kelola grup**, juga tombol di info grup: nama, deskripsi, dan foto grup, untuk semua anggota
  kecuali admin membatasinya; dan untuk admin, siapa yang boleh mengirim atau mengubah info,
  persetujuan anggota baru, permintaan bergabung, tautan undangan (salin atau atur ulang), menambah
  anggota, dan menu tiap anggota untuk menjadikannya admin atau mengeluarkannya;
- di **Permintaan bergabung** di sana, Spasi mencentang orangnya, lalu **Setujui** atau **Tolak** berlaku
  untuk semua yang dicentang. Permintaan baru dibacakan seperti pesan, dan Enter padanya di chat membuka
  daftar yang sama;
- **Kunci chat**: chatnya keluar dari daftar chat, dan hanya kode rahasia Anda yang membukanya, lewat **Chat terkunci** di
  Pengaturan. Begitu chatnya ditinggalkan, ia terkunci lagi. Kodenya dibuat di WhatsApp di ponsel. Pesan baru di chat
  terkunci dibacakan tanpa menyebut namanya;
- **Privasi chat lanjutan**, yang mencegah orang mengekspor chat: apakah sedang aktif, dan kalau WhatsApp mengizinkannya
  di komputer, mengaktifkan atau menonaktifkannya;
- blokir atau buka blokir, laporkan, bersihkan chat, keluar dari grup atau hapus chat, masing-masing
  ditanyakan dulu.

Info grup juga menyebut **tag** yang dipasang tiap anggota untuk dirinya, misalnya pekerjaannya, dan **Tag anggota saya**
mengubah milik Anda.

### Menulis dan mengirim

- Tulis di **Ketik pesan** (Alt+E) lalu tekan **Enter** untuk mengirim. Ketik @ di grup untuk
  menyebut seseorang: panah atas dan bawah memilih, Enter mengambilnya. **@all**, yang pertama di daftar
  itu, menyebut semua orang di grup sekaligus; di grup besar WhatsApp hanya mengizinkannya untuk admin. Ketik : dan awal nama emoji
  dalam bahasa Inggris, seperti :grin atau :fire, untuk emoji: panah kiri dan kanan memilih, Enter
  mengambilnya.
- **Shift+Enter** membuat baris baru. **Ctrl+B**, **Ctrl+I**, dan **Ctrl+Shift+X** membuat teks yang
  dipilih tebal, miring, atau dicoret, seperti di WhatsApp; ditekan lagi, formatnya dilepas. Pesan
  dibacakan tanpa tanda formatnya; Alt+C menampilkannya seperti yang ditulis.
- Untuk membalas satu pesan, pilih pesannya lalu tekan **Alt+R**; Escape membatalkan balasan.
- **Lampirkan** (Alt+A) membuka menu lampiran seperti di WhatsApp: **Dokumen**, **Foto dan video**,
  **Audio**, **Kontak**, **Polling**, di grup **Acara**, **Stiker**, **GIF**, dan **Jadwalkan pesan**. File yang dipilih lewat
  Dokumen dikirim sebagai dokumen, termasuk foto; lewat yang lain dikirim sebagai foto, video, atau
  audio. Anda juga bisa menyalin file di File Explorer, atau mengambil gambar layar dengan Print Screen, lalu
  menekan **Ctrl+V** di kotak pesan; gambar dikirim sebagai foto.
- **Jadwalkan pesan**, di menu Lampirkan, mengirim nanti: yang sudah Anda ketik, atau satu foto atau video dengan
  tulisan itu sebagai keterangannya, pada tanggal dan jam yang Anda pilih, dari 10 menit sampai 14 hari ke depan.
  WhatsApp yang mengirimnya, jadi komputer ini boleh mati. **Pesan terjadwal**, di Opsi lainnya, menampilkan yang masih
  menunggu; **Delete** membatalkannya. WhatsApp mengaktifkan ini bertahap per akun, dan add-on memberi tahu kalau
  akun Anda belum kebagian.
- File yang Anda pilih atau tempel ditampilkan dulu sebelum dikirim, seperti di WhatsApp: daftar berisi
  nama, jenis, dan ukuran tiap file, beserta durasi, ukuran gambar, atau jumlah halamannya, dan kotak
  **keterangan** untuk file yang dipilih. Yang sudah Anda ketik di kotak pesan menjadi keterangan pertama.
  **Enter** mengirim, Shift+Enter membuat baris baru, dan **Ctrl+Tab** pindah ke file berikutnya. Di
  daftarnya, Enter membuka file untuk dicek dan Delete menghapusnya dari kiriman. **Kirim sebagai dokumen**
  menjaga kualitas penuh foto atau video, **Tambah file** atau Ctrl+V menambah file lagi, dan **Buang**
  (Escape) tidak mengirim apa pun: Anda ditanya dulu kalau sudah menulis keterangan atau memilih beberapa
  file. Kalau pengiriman gagal, Enter di kotak pesan menampilkan lagi file yang belum terkirim.
- **GIF**, di menu Lampirkan, dibuka dengan GIF yang populer. Ketik sebuah kata lalu tekan Enter untuk mencari yang lain,
  pilih berdasarkan deskripsinya, lalu tekan **Kirim**. Kata itu dikirim ke GIPHY atau Klipy, layanan yang dipakai
  WhatsApp sendiri untuk ini.
- **Polling** juga menawarkan tanggal berakhir dan menyembunyikan siapa yang memilih, kalau WhatsApp mengizinkannya.
- Selama Anda menulis, lawan bicara melihat "mengetik…", seperti di WhatsApp.
- **Menerjemahkan**, hanya saat Anda minta: **Ctrl+T** di sebuah pesan membacakannya dalam bahasa Anda
  (tekan dua kali untuk menampilkan terjemahannya dan membacanya baris demi baris). **Ctrl+T** di kotak
  pesan mengganti tulisan Anda dengan terjemahannya ke bahasa yang Anda pilih, misalnya Inggris, untuk
  dicek sebelum menekan Enter; Ctrl+T lagi mengembalikan kata-kata Anda. Pilih kedua bahasanya di
  pengaturan add-on. Terjemahan memakai Google Translate dan butuh internet.

### Voice note

| Tombol | Fungsinya |
|---|---|
| Ctrl+R | Mulai merekam. Saat merekam: berhenti dan memutarnya. Sesudahnya: memutarnya lagi. |
| Ctrl+Shift+R | Mengirimnya, menghentikan rekaman dulu kalau perlu. |
| Ctrl+Shift+D | Menjeda atau melanjutkan rekaman. |
| Ctrl+D | Membuangnya. |

Voice note direkam dari suara asli mikrofon Anda, tanpa peredam gema, peredam bising, dan pengatur
volume otomatis browser, dan pada 128 kilobit per detik, jauh lebih jernih daripada perekam WhatsApp
sendiri. Semuanya bisa diubah di pengaturan add-on. Voice note direkam dalam mono: stereo bisa
dinyalakan di sana untuk mikrofon dua kanal, tetapi WhatsApp di iPhone tidak memutar voice note stereo.

### Tombol pada pesan

| Tombol | Fungsinya |
|---|---|
| Enter | Memutar pesan suara atau suara video (Enter lagi menjeda, lalu melanjutkan; Escape menghentikan); membuka foto atau dokumen; memilih di polling; detail acara. Di pesan teks, menampilkan seluruh teksnya di kotak baca-saja, untuk dibaca per huruf, kata, atau baris, dengan tombol **Balas** dan **Salin semua**; Escape menutupnya. Di tautan ke video, seperti di YouTube atau TikTok, suara videonya diputar di sini, seperti WhatsApp memutarnya di chat: Enter lagi menjeda dan melanjutkan, panah kiri dan kanan mundur dan maju 5 detik, Escape menghentikan. Enter di video lain langsung memutar video itu. Di pesan dengan beberapa tautan video, Enter menanyakan mana yang diputar. Selama sesuatu diputar, pemutar muncul setelah tombol-tombol kotak pesan (Tab dari **Rekam voice note**): **Jeda atau putar**, **Mundur 10 detik**, **Maju 10 detik**, **Hentikan**, dan **Volume**, yaitu volume voice note di pengaturan. Pesan suara yang berurutan diputar beruntun, dan kursor ikut pindah. Di pesan suara, Tab menuju slider posisinya: panah kiri dan kanan mundur dan maju 5 detik, Page Up dan Page Down 30 detik. Tab lagi menuju tombol **Kecepatan**. Shift+Tab dari kotak pesan langsung ke daftar pesan. |
| Ctrl+S | Pesan suara 1x, 1,5x, 2x, atau 2,5x, sama seperti tombol **Kecepatan** di sebelah slider. |
| Alt+C | Kotak yang sama untuk semua pesan yang punya teks, seperti keterangan foto atau pesan dengan tautan video. |
| Ctrl+C | Menyalin teks pesan. |
| Alt+Y | Memberi reaksi emoji. |
| Alt+R | Membalasnya. |
| Alt+F | Meneruskannya ke satu chat atau lebih, sama seperti **Teruskan** di menunya (tombol Applications). Pesan Anda maupun pesan orang lain, apa pun yang boleh diteruskan menurut WhatsApp: tidak untuk panggilan, pemberitahuan, atau pesan yang dihapus. |
| Alt+D | Menyimpan filenya ke folder pilihan Anda. File yang butuh waktu memberi tahu sudah sampai mana di 25, 50, dan 75 persen, begitu juga file yang Anda kirim; **Ctrl+J** di mana saja di jendela langsung menyebutkannya. |
| Alt+L | Membuka tautan di dalamnya, di browser biasa Anda. Di pesan bertautan, Tab dari daftar pesan juga menuju tombol untuk setiap tautan. Link WhatsApp dibuka di sini: link undangan grup menanyakan apakah Anda ingin bergabung, link channel apakah Anda ingin mengikutinya, dan link wa.me membuka chat itu. |
| Alt+I | Untuk pesan Anda: siapa yang menerima, membaca, dan memutarnya, dan kapan. |
| Alt+P | Meta AI mendeskripsikan foto, lalu deskripsinya dibacakan. Foto dikirim ke chat Anda dengan Meta AI beserta pertanyaannya, seperti yang bisa Anda lakukan di WhatsApp, dan tetap tersimpan di sana bersama jawabannya. Pertanyaannya ada di pengaturan add-on, dan Anda bisa menulis pertanyaan sendiri. |
| Delete | Menghapusnya, untuk Anda atau untuk semua orang. |
| Applications | Menunya: juga bintangi, edit, sematkan 24 jam, 7 hari, atau 30 hari, balas secara pribadi di grup, lihat siapa yang bereaksi, jawab acara, dan **Orang yang disebut** di grup: chat pribadi, profil, dan nama masing-masing untuk disalin. |

### Memilih beberapa pesan atau chat

Seperti mode Pilih di WhatsApp, di daftar chat dan di pesan sebuah chat:

- **Shift+Panah bawah** dan **Shift+Panah atas** memilih sambil bergerak; **Spasi** memilih atau batal
  memilih satu; **Ctrl+A** memilih semua. Bunyi tik pelan terdengar saat sampai di item terpilih.
  **Escape** membatalkan pilihan.
- Dengan pesan terpilih, **Ctrl+C** menyalinnya seperti WhatsApp (`[10:15, 8/11/2026] Nama: teks`),
  **Alt+F** meneruskannya, **Delete** menghapusnya, dan tombol Applications juga bisa membintanginya.
- Dengan chat terpilih, tombol Applications mengarsipkan, membisukan, menyematkan, menandai sudah
  atau belum dibaca, atau menghapus semuanya. Grup yang masih Anda ikuti tidak dihapus: keluar dulu.

## Status

**Status** (Ctrl+2) menampilkan orang yang membuat status, yang belum dilihat lebih dulu. Enter
menampilkan statusnya:

- Panah ke status berikutnya dan sebelumnya, Ctrl+panah ke orang berikutnya dan sebelumnya.
- Status suara dan video diputar sendiri di dalam add-on. Enter menghentikan atau memutarnya lagi,
  dan mendeskripsikan foto.
- Alt+Y menyukai, Alt+R membalas di chat orangnya, Alt+D menyimpan foto, video, atau suaranya sebagai
  file.
- Melihat status menampilkan Anda di daftar yang melihat, seperti di WhatsApp.

Di bawah daftarnya: **Tulis status** (teks, dengan warna latar dan huruf), **Kirim foto atau video**,
dan **Status saya**, yang menyebut siapa saja yang melihat setiap status Anda dan bisa menghapusnya.

## Panggilan

Saat ada yang menelepon, add-on berdering sampai Anda mengangkat atau menolak, dan menyebut siapa, di mana pun Anda berada.
**NVDA+Alt+A** mengangkat dan **NVDA+Alt+H** menolak. Jendela panggilan muncul tanpa mengambil fokus.

Selama panggilan:

- **NVDA+Alt+M** mematikan atau menyalakan mikrofon dari program apa pun, dengan bunyi kecil untuk
  masing-masing. Di jendela panggilan atau jendela WhatsApp, Ctrl+M melakukan hal yang sama.
- **Escape** menyembunyikan jendela panggilan dan panggilan tetap berjalan, jadi Anda bisa terus chat.
  Jendela WhatsApp lalu menampilkan baris di atas dengan **Kembali ke panggilan** dan **Bisukan
  mikrofon**.
- **Chat** (Ctrl+T) di jendela panggilan membuka chat dengan orang atau grup itu; NVDA+Alt+A kembali ke panggilan.
- NVDA+Alt+H mengakhiri panggilan. Kalau orang lain membisukan Anda, NVDA mengucapkannya.

Untuk menelepon: **Ctrl+Shift+C** di chat, atau Opsi lainnya, **Mulai panggilan suara grup**, di grup.
Grup yang sedang ada panggilan menyebut "panggilan sedang berlangsung" di daftar chat dan di bagian
atas **Panggilan** (Ctrl+3), tempat Enter bergabung. Kalau Anda diundang lagi, bergabung berarti
mengangkat panggilannya.

Di panggilan grup, jendela panggilan juga punya:

- daftar **Peserta**, yang ada di panggilan lebih dulu: siapa yang dibisukan, siapa yang mengangkat
  tangan, siapa yang belum bergabung; tombol Applications pada seseorang memintanya membisukan
  mikrofon;
- **Angkat tangan** (Ctrl+H) dan **Reaksi**, yang mengirim emoji ke semua peserta;
- **Ctrl+Shift+G**, di jendela panggilan atau jendela WhatsApp: siapa yang sedang berbicara.

NVDA menyebut siapa yang bergabung, keluar, mengangkat tangan, dan memberi reaksi, masing-masing
dengan bunyi kecilnya sendiri.

Panggilan diangkat dengan mikrofon dan tanpa kamera. Di pengaturan add-on Anda memilih mikrofon,
speaker, dan seberapa banyak pengolahan suara untuk panggilan. Untuk berganti saat panggilan, misalnya
dari headset ke speaker laptop, tekan **Mikrofon dan speaker** di jendela panggilan: panggilannya
langsung pindah. Voice note dan status diputar di speaker yang sama.

Panggilan di browser tersembunyi tetap berjalan saat NVDA dimulai ulang atau memuat ulang add-on-nya
(NVDA+Ctrl+F3). Setelah NVDA kembali, add-on tersambung lagi dengan sendirinya, mengucapkan "Panggilan
dengan … masih tersambung", dan menampilkan jendela panggilan. Kalau NVDA tidak kembali dalam dua menit
dan tidak ada panggilan, WhatsApp ditutup; WhatsApp juga ditutup bersama Windows, dan saat Anda
menutupnya sepenuhnya.

## Bersama Telegram Access

WhatsApp Access dan [Telegram Access](https://github.com/InfiArtt/telegram-access) bekerja seperti satu add-on kalau keduanya terpasang:

- **Satu set tombol panggilan.** NVDA+Alt+A menerima atau menampilkan lagi panggilan, NVDA+Alt+H menolak atau mengakhirinya, dan NVDA+Alt+M mematikan atau menyalakan mikrofon, di add-on mana pun panggilannya. Kalau keduanya sama-sama ada panggilan, tombolnya bekerja untuk add-on yang lebih dulu menerimanya dari NVDA.
- **NVDA+Ctrl+Tab berpindah antara dua jendela.** Di jendela WhatsApp tombol ini membuka jendela Telegram Access, dan di jendela Telegram Access kembali ke sini; kalau jendela yang lain belum terbuka, dibuka dulu.
- **Satu jendela sekaligus.** Jendela yang Anda tinggalkan disembunyikan setelah yang lain tampil, jadi Escape hanya menutup jendela tempat Anda berada. Jendela yang disembunyikan tidak ditutup: NVDA+Ctrl+Tab, atau tombolnya sendiri, menampilkannya lagi seperti saat ditinggalkan. Jendela yang sedang membuka dialog tetap tampil.
- **Di tempat lain tidak ada yang berubah.** Di luar dua jendela ini, NVDA+Ctrl+Tab tetap untuk NVDA dan programnya seperti biasa.
- Tanpa Telegram Access, NVDA+Ctrl+Tab memberi tahu bahwa add-on itu belum terpasang, atau terpasang tapi tidak berjalan.

## Berbintang, Saluran, dan Komunitas

- **Berbintang** (Ctrl+5) menampilkan pesan berbintang dari semua chat. Enter membuka chatnya di
  pesan itu; tombol Applications menyalin atau menghapus bintang.
- **Saluran** (Ctrl+6) menampilkan saluran yang Anda ikuti. Enter membukanya: postingan dibaca
  seperti pesan, Alt+Y memberi reaksi, dan hanya admin saluran yang bisa memposting. **Cari saluran**
  mencari di direktori WhatsApp; menu saluran bisa berhenti mengikutinya.
- **Komunitas** (Ctrl+7) menampilkan komunitas Anda. Enter menampilkan grup-grupnya, pengumuman
  lebih dulu. Enter membuka grup yang Anda ikuti, atau meminta bergabung ke grup yang belum.
  Di grup pengumuman, setiap pengumuman menyebut jumlah balasannya; Alt+R menampilkan balasan itu
  dan Anda bisa ikut membalas.

## Pengaturan WhatsApp Anda

**Pengaturan** (Ctrl+8) berisi pengaturan WhatsApp sendiri:

- **Profil**: nama, info, dan foto Anda.
- **Privasi**: terakhir dilihat, online, foto profil, info, siapa yang bisa menambahkan Anda ke grup,
  tanda dibaca, dan membisukan penelepon tak dikenal.
- **Kontak yang diblokir**: Enter membuka blokir.
- **Chat terkunci**: meminta kode rahasia Anda, lalu menampilkan daftarnya.
- **Pengaturan add-on**: membuka pengaturan di bawah ini.

## Notifikasi, suara, dan volume

Pesan baru dibacakan dengan suara, sebagai ganti notifikasi WhatsApp sendiri. Di menu chat,
**Notifikasi untuk chat ini** mengatur aturan chat itu sendiri: selalu dibacakan (walaupun dibisukan)
atau tidak pernah, suaranya sendiri (salah satu suara add-on atau file WAV Anda), dan seberapa banyak
yang diucapkan.

Ada lima volume: suara pesan baru dan nada dering; suara add-on lainnya; voice note dan video di chat;
status; dan lawan bicara di panggilan. Di jendela WhatsApp, jendela status, atau jendela panggilan,
**F6** memilih volume mana, **F7** menurunkan dan **F8** menaikkannya 5 persen. Perubahannya langsung
berlaku dan disimpan.

## Pengaturan add-on

Menu NVDA, Preferences, Settings, **WhatsApp Access**. Panelnya pendek: bahasa, pesan baru mana
yang dibacakan, dan pemeriksaan versi baru ada di sana, dan sebuah tombol membuka tiap kelompok
pengaturan lain di dialognya sendiri. **OK** di dialog itu menyimpan perubahan Anda dan **Cancel**
mengembalikannya; **OK** atau **Apply** NVDA menyimpan semuanya, seperti pengaturan NVDA sendiri.

- **Koneksi dan browser**: cara menjangkau WhatsApp (browser tersembunyi atau browser Anda), browser
  yang dipakai, dan menyala bersama NVDA. **Putuskan tautan komputer ini** keluar dari WhatsApp di sini
  dan menghapus data browser tersembunyi, dan **Tutup WhatsApp sepenuhnya** menghentikannya;
- **Pembacaan dan petunjuk**: membacakan pesan baru menggantikan notifikasi WhatsApp, apakah isinya
  ikut dibacakan, nomor telepon orang yang tidak ada di kontak, petunjuk (tombol yang perlu ditekan
  berikutnya), dan membacakan voice note berikutnya;
- **Suara dan volume**: suara add-on; suara untuk chat pribadi dan untuk grup (berbeda sejak awal,
  supaya bisa dibedakan) dan nada dering: milik add-on, salah satu nada dering Windows, tidak ada, atau
  file WAV Anda sendiri. Bergerak di daftarnya memutar tiap suara, dan **Putar** memutar pilihan itu
  lagi atau menghentikannya. **Buka folder suara Anda sendiri**: file WAV yang Anda taruh di sana
  dengan nama salah satu suara add-on, misalnya sent.wav atau openChatMessage.wav (pesan di chat yang
  sedang dibuka), diputar menggantikannya. Folder itu berisi daftar namanya. Kelima volume berupa
  slider: panah menggeser 1 persen, Page Up dan Page Down 10;
- **Mikrofon, speaker, dan voice note**: mikrofon dan speaker, pengolahan suara di panggilan, dan voice
  note: stereo, suara asli mikrofon, kualitas;
- **Terjemahan dan Meta AI**: bahasa tujuan Ctrl+T, dan pertanyaan yang diajukan ke Meta AI tentang
  foto (Alt+P).

## Pembaruan

WhatsApp Access diterbitkan di
[halaman GitHub-nya](https://github.com/InfiArtt/whatsapp-access/releases), bukan di NVDA Add-on
Store. Sehari sekali, tak lama setelah NVDA menyala, add-on mencari versi baru di sana. Kalau ada,
add-on menampilkan apa yang baru dan menawarkan **Unduh dan pasang**; NVDA memasangnya dan meminta
dimulai ulang. **Nanti saja** menanyakan lagi keesokan harinya. Anda juga bisa memeriksa sekarang:
pengaturan add-on, **Periksa pembaruan sekarang**. File-nya dicocokkan dengan checksum dari GitHub
sebelum dipasang, dan add-on tidak mengirim apa pun tentang Anda.

Kadang WhatsApp Web berubah sehingga versi add-on yang lama tidak bisa dipakai lagi. Versi barunya
lalu menjadi **update wajib**: setiap kali NVDA menyala, walaupun pemeriksaan harian dimatikan,
add-on mencarinya, dan kalau ada, WhatsApp ditutup (kecuali saat panggilan, yang tetap berjalan) dan
tetap tertutup sampai update dipasang. NVDA+Shift+W menawarkan update itu lagi. Pemeriksaan ini
hanya meminta daftar rilis dari GitHub; seperti saat membuka halaman web mana pun, GitHub melihat
alamat internet komputer Anda.

## Memakai browser Anda sendiri

Kalau Anda memilih WhatsApp Web di browser Anda sendiri, bukan browser tersembunyi:

1. Buka web.whatsapp.com dan masuk, di Brave, Google Chrome, atau Microsoft Edge.
2. Nyalakan remote debugging di sana, sekali: buka tab baru dengan Ctrl+T, ketik
   `brave://inspect/#remote-debugging` (di Chrome `chrome://inspect/#remote-debugging`, di Edge
   `edge://inspect/#remote-debugging`), lalu centang "Allow remote debugging for this browser
   instance".
3. Setiap kali browser dinyalakan, NVDA+Shift+W yang pertama membawanya ke depan dengan pertanyaan
   "Allow remote debugging?". Fokusnya ada di Cancel: tekan Shift+Tab, lalu Enter, untuk
   mengizinkan.

Selama add-on tersambung, browser menampilkan baris yang menyebut ia sedang dikendalikan perangkat
lunak: itu add-on ini.

## Kalau ada masalah

- **"Still connecting to WhatsApp Web"**: WhatsApp sedang menyala, yang butuh sampai setengah menit
  setelah NVDA menyala. Coba lagi sebentar.
- **WhatsApp kehilangan koneksi**: NVDA mengucapkannya setelah beberapa detik dan lagi saat
  tersambung kembali. Pesan yang Anda kirim sementara itu terkirim begitu tersambung.
- **Ada pertanyaan terbuka tapi tidak terjangkau**: kembali ke jendela WhatsApp; add-on membawa Anda
  ke pertanyaan yang terbuka.
- **Anda diminta menautkan lagi**: WhatsApp mengeluarkan komputer ini dari perangkat tertaut. Tautkan
  lagi seperti pertama kali.

## Privasi

Add-on hanya berbicara dengan browser di komputer Anda sendiri, dan memeriksa bahwa program yang
diajak bicara memang browser itu. Add-on tidak mengirim pesan Anda ke mana pun, kecuali satu hal yang
Anda pilih setiap kali: Ctrl+T mengirim teks yang diterjemahkan ke Google Translate. Tidak ada yang
diterjemahkan dengan sendirinya.

WhatsApp tidak menyediakan akses seperti ini secara resmi. Add-on memakai WhatsApp Web seperti Anda
memakainya, dari akun Anda sendiri, tetapi ketentuan WhatsApp tidak mengizinkan mengubah cara kerja
aplikasinya. Gunakan dengan pertimbangan Anda sendiri.

## Dukung WhatsApp Access

WhatsApp Access gratis, dan dibuat di waktu luang. Jika add-on ini membantu Anda, Anda bisa mendukung
pengembangannya dengan berdonasi melalui [PayPal](https://paypal.me/rafli23115). Ada juga tombol
**Donasi** di Pengaturan NVDA, kategori WhatsApp Access.

Anda juga bisa berdonasi lewat QRIS, dari aplikasi bank atau dompet digital mana pun: simpan
[gambar kode QRIS](qris.jpg), lalu pilih gambar itu dari galeri di pemindai QRIS aplikasi Anda. Donasi
QRIS untuk WhatsApp Access diterima atas nama **QISTI AJA** (NMID ID1026662077126); pastikan nama itu yang
muncul di aplikasi Anda sebelum membayar.

## Lisensi

GNU General Public License, versi 2 atau lebih baru. Lihat COPYING.txt.
