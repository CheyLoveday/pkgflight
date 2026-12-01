# Pure-Python template prototype

This declarative Copier template exercises PF-W08-T01's early prototype. The smoke check creates a disposable Git repository, tags it, resolves that tag to a full commit and renders from that commit. The generated answers retain the template tag. W08 selects the distributed template revision and integrates reviewed preview and apply with the PkgFlight CLI.

```sh
PIP_FIND_LINKS=/path/to/offline/wheelhouse python tests/integration/template_prototype.py
```

Run with Copier 9.19.1 in a disposable environment. The wheelhouse supplies setuptools 80.9.0. The generated workflow uses read-only source checks. Deployment and adoption approval belong to the later wave.
