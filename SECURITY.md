# Security

This project is a browser with someone's real sessions inside it. Treat security reports seriously —
and please report them privately.

Email devteam@vcloudcasa.co rather than opening a public issue, and allow a reasonable window to fix
it before disclosing.

## The expected posture, so you can tell a bug from a design decision

- The browser is contained *from your network*, not from itself. It is not a sandbox for hostile
  websites.
- Neither door has authentication beyond the firewall line except the human's HTTPS login. If you
  expose `9222` to a subnet, or to the internet, you have published a remote control for a logged-in
  browser. Do not.
- The agent is expected to stop at credential fields. That is an instruction to the agent, not a
  mechanism in this software. If you need it enforced, enforce it in your agent's tool permissions.

A report that the agent can type a password is a report about your prompt, not about this repo. A
report that either door answers from an address you did not name is a genuine bug worth filing.
