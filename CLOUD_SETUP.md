# Daily report without your PC (GitHub Actions)

Every morning at about 8:00 AM India time, GitHub runs `daily_pipeline.py` and
emails you the new matches with their tailored resumes attached.

## 1. Make the repository private
GitHub > Settings > General > Danger Zone > Change visibility > Private.
The run log lists job titles and companies, so the schedule stays off while the
repository is public. Private repositories include a monthly allowance of free
Actions minutes.

## 2. Add four secrets
Settings > Secrets and variables > Actions > New repository secret.

| Name | Value |
|---|---|
| `GEMINI_API_KEY` | from your `.env` |
| `GMAIL_ADDRESS` | from your `.env` |
| `GMAIL_APP_PASSWORD` | from your `.env` |
| `PROFILE_JSON` | the whole contents of your `profile.json` |

To copy your profile in PowerShell:

```powershell
Get-Content profile.json -Raw -Encoding UTF8 | Set-Clipboard
```

Update `PROFILE_JSON` whenever you change your profile.

## 3. Test it
Actions tab > Daily job report > Run workflow. It takes several minutes, then
the email arrives. A red run means something failed; open it to read why.

## Good to know
- Turn off the Windows scheduled task, or you will get two reports:
  `Disable-ScheduledTask -TaskName "AutoJobAgent Daily"`
- The cloud run keeps its own job list. Jobs it finds do not appear in the
  dashboard on your PC; use "Add a job you found yourself" for ones you want to track.
- Job boards sometimes block cloud servers, so it may find fewer jobs than your PC.
- GitHub may delete the saved job list if the workflow stops running for a week.
  The next run then starts fresh and can list old jobs again.
