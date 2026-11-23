# On-time 8 AM trigger with cron-job.org

GitHub's own schedule can start hours late. cron-job.org starts on the minute and tells GitHub to "run now" at 07:50;
the job builds the picture and sends it at exactly 08:00. GitHub's four built-in start times stay as a backup,
and the picture is still sent only once a day.

## Step 1: GitHub access key (only allowed to start this job)
1. Open https://github.com/settings/personal-access-tokens/new
2. **Token name:** `cron-job tech update`
3. **Expiration:** choose *Custom* → 1 year (set a reminder to renew it)
4. **Repository access:** *Only select repositories* → `tech-news-automation`
5. **Permissions → Repository permissions → Actions:** *Read and write* (leave everything else as is)
6. Click **Generate token** and copy it (starts with `github_pat_`). You will paste it in step 2.

## Step 2: cron-job.org
1. Sign up free at https://cron-job.org and log in.
2. **Settings** (top right): set your **Time zone** to `Asia/Kathmandu`.
3. **Cronjobs → Create cronjob**
   - **Title:** `Tech update 8 AM`
   - **URL:** `https://api.github.com/repos/ashok-lamichhane/tech-news-automation/actions/workflows/daily.yml/dispatches`
   - **Execution schedule:** *Every day at* `07:50`
4. Open the **Advanced** tab:
   - **Request method:** `POST`
   - **Headers** (add three):

     | Key | Value |
     |---|---|
     | `Accept` | `application/vnd.github+json` |
     | `Authorization` | `Bearer ` followed by your token from step 1 |
     | `X-GitHub-Api-Version` | `2022-11-28` |
   - **Request body:**
     ```json
     {"ref":"main","inputs":{"send_at_8":"true"}}
     ```
5. **Save**.

## Step 3: check it
Press **Test run** on the cronjob. A good result is **204 No Content**.
- About 1–2 minutes later you get a picture on Telegram: that confirms the whole chain works.
  (From tomorrow, a test after the 8 AM picture went out sends nothing: the job sees it was already sent.)
- 401 / 403 → the token is wrong or lacks *Actions: Read and write*. 404 → the URL has a typo.

## Every day after that
07:50 cron-job.org starts the job → about 1 minute to build → waits → you get the picture at **08:00**.
