London After Dark
Tower Hill to Cloth Fair • 18 stops • approximately 5.5 km • allow about three hours

Open the GitHub Pages site in Safari, choose Start the walk and swipe between stops.
GPS is optional. Confirm your arrival before starting each chapter. Use public
pavements, follow local signs and skip closed gates. Images are reconstructions.
The welcome and each stop include walking directions. Check local conditions on the day.

The app opens in reading mode. In Audio, choose a device voice or import your own
recordings. The welcome uses 00.mp3, stops use 01.mp3 through 18.mp3 and the closing
track uses 19.mp3. Imports and progress stay in this browser. Keep a separate copy
of your recordings. No paid recordings are bundled.

The app caches the text and illustrations where supported. Open the walk online
before leaving. Live maps, directions and some voices need a connection.

Recording the narration (for the walk owner)

Use Actions → London After Dark - 20 tracks → Run workflow on main.
Check only validates the text inside index.html without using ElevenLabs.
Batch 01-19 records the 18 stops and the closing track. It skips the welcome.
Keep Start at set to 01 for the full batch. Each numbered option records only
one track, including 00 if you explicitly choose to replace the welcome.

Recording spends credits. This is a public repository. Anyone signed into
GitHub with read access can download the recordings for seven days. Get the
ZIP under Artifacts, extract it and import the MP3s in Audio. Add the approved
00.mp3 separately if it is not already saved. Nothing is committed automatically.

If a batch stops, download the completed tracks and check ElevenLabs history
before paying again. Start a new batch at the first missing track only if the
rest are also missing. Use individual options to fill any gaps. The workflow
does not retry billable requests or remember tracks from previous runs.

Edit each script in the walk data in index.html and update its words field.
Run python3 scripts/narrate.py from the repository root for a free local check.
