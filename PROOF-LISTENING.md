# Proof-listening to Paladin’s Rise

From ~/personal/paladin-review, run `./narrate start` once per login.
Save edits in the numbered Markdown files in chapters/. The narrator follows
filelist.txt and skips the part dividers. Each finished MP3 appears in
narration/ beside a JSON file listing the start time in seconds and text
of each passage. To flag a problem, give the chapter number, timestamp
and a few words from the passage.

| Command | What it does |
| --- | --- |
| `./narrate --status` | Show which chapters are current and how many passages still need recording. |
| `./narrate stop` | Stop the background reader and free the model memory. Finished clips stay on disk. |
| `./narrate start` | Resume in the background and watch for edits until logout. |
| `./narrate 1 2` | With the background reader stopped, update just Chapters 1 and 2. |
| `./narrate` | Update the whole book once in the foreground. |
| `./narrate --watch 1` | Watch just Chapter 1 in a terminal until Control-C. |

The reader checks for saves every five seconds between chapters. It finishes
the current chapter before revisiting earlier chapters. If you edit the chapter
being read, it checks the source again before replacing the MP3. Reopen the
track in your player to hear the new version. Keep the Mac awake for a long
run. Check narration/progress.log for completed tracks and narration/errors.log
for diagnostics. Failed chapters get another try in 15 minutes or after an edit.

The reader uses the local Yomi audio environment, Chatterbox Turbo model
cache, narrator reference and voice processing settings, plus FFmpeg.
It records short passages separately and leaves a longer pause at scene
breaks. The hidden narration/.clips folder retains earlier takes so undoing
an edit can reuse them. All audio, logs and timing files stay out of Git.
Restart the reader after changing the voice settings or chapter list.
