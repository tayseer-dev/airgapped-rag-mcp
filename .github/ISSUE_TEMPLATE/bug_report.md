---
name: Bug report
about: Setup, indexing or search does not work as expected
labels: bug
---

**What happened**

**What you expected**

**Steps to reproduce**
1.
2.

**Environment**
- Server hardware and RAM:
- Debian version (`cat /etc/debian_version`):
- Laptop OS and Claude client (Claude Code / Desktop, version):

**Logs**
<!-- Paste the output of the commands below. Remove any private document text first. -->
```
systemctl status rag-watcher rag-mcp --no-pager
journalctl -u rag-watcher -n 50 --no-pager
```
