# Security policy

Please report vulnerabilities privately, not in a public issue.

1. Open the Security tab of this repository.
2. Choose "Report a vulnerability".
3. Say what is wrong, how to reproduce it and what an attacker could do with it.

I reply within seven days. Only the version on the website gets security fixes.

Redress has no server, no accounts and no cookies. The model runs in the visitor's browser, and everything it writes counts as untrusted: it reaches the page as plain text only, and every tool call goes through the rules in `site/public/src/desk/shop.js`. A message that makes the shop send more money than the customer paid, or that puts HTML into the page, is the report I most want to see.

There is one key, for Hugging Face, and it is a GitHub secret. Only the workflow that publishes the model can read it, and that one never runs for the pull request of a stranger.
