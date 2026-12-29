# Atlas | Accounts and research history

## Try it on Windows

Extract this entire archive into a new folder. Use Python 3.12 and double-click Start-Windows.bat inside the extracted folder. Initial installation needs internet. Keep the console open. The launcher opens the correct address after startup, preferring port 8001. Stop an older Atlas server if you want to use that same port. Keep using the same extracted folder for local history.

Create a username with 3–32 English letters, digits or underscores. Usernames are case-insensitive. Use a unique password of 12–128 characters and keep it in a password manager. Anyone with access to the site can register. This demo has no email verification or forgotten-password recovery.

1. Select Create account. Ask "Which project powers the library and what is its budget?"
2. Ask another question in the same chat, for example "How many students are in Orion?" Open the previous question above the composer to inspect its answer.
3. Click New chat to separate topics. Search saved titles, rename a conversation or delete it permanently. Sign out, sign in again and reopen a saved chat.
4. Guests can try research without saving it. Only signed-in research runs are saved. Baseline comparisons are temporary. The engine researches each question independently. Include the subject in follow-up questions. A chat holds up to 50 questions.

## Optional cloud tools

Local research requires no keys. For Gemini and Tavily, privately add a file named .env next to app.py with GEMINI_API_KEY and TAVILY_API_KEY, each followed by = and its value on a separate line. Replace previously exposed keys first. Do not share .env, the console, .venv, atlas.db or any database URLs. Do not copy old project files over this version.

The Windows launcher generates a separate temporary access code in the console when provider keys are present. Enter that code under Sources & limits, tick the desired providers and try "Web: What is retrieval augmented generation?" The code changes at each launch. No API keys go into browser forms. Gemini receives the question and selected passages. Tavily receives search queries. Each baseline is a separate run. Configured estimates are not invoice caps. Apply provider quotas as appropriate.

## Portfolio deployment with Render Free and Neon Free

1. Create a signed-in Free project at https://neon.com/ and select Connect. Copy the PostgreSQL connection string including its SSL parameters. Use the direct connection for this small service. Treat this URL like a password. Never place it in your repository or paste it in chat.
2. Extract this ZIP. Put its contents in a new GitHub repository with render.yaml and app.py at the root. Include docs/field-notes.md. Do not add any local database, .env, virtual environment or private documents.
3. At https://dashboard.render.com choose New → Blueprint and select the repository. Enter the Neon connection string in DATABASE_URL. Check that the preview shows only one Free web service. No Render database is needed. For an existing service set DATABASE_URL manually in Environment and redeploy.
4. Stay on the free plans and avoid adding a payment method or enabling paid usage. Leave all cloud AI credentials unset for this demo. The included examples, account registration, private chat history, document retrieval, agent trace and baseline comparison work without them. Live Gemini and Tavily are disabled by default on this deployment.
5. After deployment open the assigned HTTPS address and create a test account. Try the default question. Sign out, sign back in and reopen the chat. Tables are created on first startup. Local users and chat history remain on your laptop.
6. Render Free may take about a minute to wake up after inactivity. For your resume include the GitHub link, a screenshot or short demo video and the live link. Keep a backup of anything important. Check current plan limits at https://neon.com/pricing and https://render.com/docs/free.

## Storage and limits

SQLite in atlas.db stores local accounts, sessions and conversations. Render stores these in PostgreSQL. They are separate installations. Local accounts do not automatically transfer. The demo research index is separately rebuilt from the included fictional public files. Never place private documents in the shared docs folder.

Passwords are hashed with Argon2id. Server sessions last seven days and are revoked on logout. The session cookie is HttpOnly and marked Secure on Render. Each history lookup checks account ownership. The database contains readable questions, answers, source passages and traces. People administering the database can access that content. The shared cloud code is not stored in chat history. This is a small demo with process-local rate limits, no administrator interface, and no automated retention or backup policy. Avoid sensitive content. Deletion removes the live chat row, not any external backups.

## Developer checks

Use a clean virtual environment and install requirements.txt. Run python -m unittest -v in a test folder without real keys. Provider tests use mocks. To run history tests against a disposable PostgreSQL database, supply its URL via ATLAS_TEST_URL and DATABASE_URL. Run python launch.py locally to start the application.
