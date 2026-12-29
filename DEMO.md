# 5-minute demo script

Before you start: run `./start.sh` (or `start.bat`), open http://localhost:5173. Keep `samples/demo_srs.txt` and
`samples/messy/library_srs.txt` ready. Rules mode needs no internet, so it is the safe backup if the AI is down.

1. (30 s) Problem: "Bad requirements cause most project rework. Reviewing them by hand is slow." Show the upload page.
2. (60 s) Upload `samples/messy/library_srs.txt`, mode Rules only. Show highlighted words, click one, read the reason and fix.
3. (45 s) Point at the score and the per-requirement scores. Dismiss one false alarm: "the user stays in control".
4. (60 s) Switch to Rules + AI (if configured). Show EARS rewrites and a conflict chip. If the AI is not set up, say so: the app shows a note and still works.
5. (30 s) Download the PDF report.
6. (30 s) Dashboard: defects by type and score history.
7. (30 s) Honest numbers: "On 102 labelled requirements F1 is 0.94, but 44 of them were used for tuning after a first run of 0.75, so expect less on new documents. The rules cannot understand meaning; the AI layer covers some of that."
8. Questions: how rules work (word lists + spaCy grammar), why hybrid (offline fallback), what is next (more rules, user study).
