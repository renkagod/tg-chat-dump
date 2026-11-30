# Files

With the `files` [extra](extras.md) a run also downloads what is attached to the messages: photos, videos, GIFs, voice and round video messages, music and documents. A file lands in the `files` folder inside the folder of its topic (inside the chat folder when the chat has no topics), named by the message id and the file's own name: `1045_notes.pdf`, `1043.jpg`. The message says where its file is in `extra.file.path`, and the reader shows it in place: photos, videos and GIFs in the message, voice messages and music with a player, any other file as a link.

Two settings say what is downloaded:

- `--file-size 50`, or `TG_FILE_SIZE` in `.env`: the largest file, in megabytes. The default is 20, and `0` takes files of any size.
- `--file-types photos,voice,docs`, or `TG_FILE_TYPES`: any of `photos`, `videos`, `gifs`, `voice`, `round`, `music`, `docs`, `stickers`, or `all`. The default is everything but stickers, which are the same few files sent over and over.

In the interactive mode both are under `x`, then `f`.

Files come after the messages are saved and exported, the newest first, and each one is noted as it lands. A run stopped halfway loses nothing, and the next one goes on with what is missing. A file is downloaded once; delete it from the folder and the next run brings it back, raise a limit and the next run downloads what it now allows. The extra looks at every saved message, not only the new ones, so it can be turned on for a chat dumped long ago. Only a message that is still in Telegram has a file to download.

Filters narrow it down: `--type photos --with files` downloads the photos of a chat into the filtered folder and nothing else, and `--topics 12 --with files` the files of one topic. With several accounts each takes its share. Unlike messages, files take as long as your connection needs: a chat with tens of thousands of photos is several gigabytes.

Files are decrypted by [cryptg](https://pypi.org/project/cryptg/), which is installed with tg-chat-dump on Windows, Linux on x86-64 and ARM, and Macs with Apple silicon. Elsewhere, such as an Intel Mac, it is left out, and files come at about 0.5 MB/s instead of several MB/s; `pip install cryptg` there (it needs Rust) brings the speed back.

A web page sent to the chat (`.html`, `.svg`) is saved like any other file, but the reader does not link to it: opened from the folder of the dump, a page could read the dump.
