# Working in this repo

A collection of agent skills. Each one is self-contained under `skills/<name>/`: `SKILL.md` (what an agent reads at run time), `README.md` (for people), plus whatever it runs (`scripts/`, `assets/`).

- A skill never stores user data inside its own directory; an update or reinstall replaces that directory.
- No personal data, real names, employer names or internal hostnames in this repo. It is public.
- Code, comments and log lines in English. User-facing copy may be Chinese.
- Adding a skill: create `skills/<name>/`, add a row to the table in `README.md`.
