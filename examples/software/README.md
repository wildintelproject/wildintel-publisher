# Software examples

A Software Application is published from a git repository, and one cannot be kept inside another. Make them first:

```bash
python examples/software/make_repos.py /tmp/software-examples
```

and give the wizard the `file://` address it prints.

| Example | What happens |
|---|---|
| `python-cli/` | Version 1.0.0, tagged `v1.0.0` |
| `javascript-library/` | Version 2.1.0, tagged `v2.1.0` |
| `without-citation/` | Refused: it has no `CITATION.cff` |
