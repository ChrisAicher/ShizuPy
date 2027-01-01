# Releases

ShizuPy uses PyPI Trusted Publishing. The workflow runs when a versioned GitHub
release is published. It verifies the tag against the version declared in
`pyproject.toml`, tests the project, builds and checks both distributions, then
publishes the resulting artifacts.

## One-time setup

Register a pending trusted publisher in the PyPI account with these values:

| Field | Value |
| --- | --- |
| PyPI project name | `shizupy` |
| GitHub owner | `ChrisAicher` |
| Repository | `ShizuPy` |
| Workflow filename | `publish.yml` |
| Environment | `pypi` |

See the [PyPI setup guide](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/).
Configure the GitHub `pypi` environment for trusted release deployments.
No long-lived PyPI token is required.

## First publication without a GitHub release

Open the [publish workflow](https://github.com/ChrisAicher/ShizuPy/actions/workflows/publish.yml), choose **Run workflow** on `main`, and enter the version tag from `pyproject.toml` (for example `v0.1.1`). The same build, tests and Trusted Publishing checks apply. Each package version can be published only once.

## Checklist

1. Confirm the licence and review changes.
2. Update the version in `pyproject.toml` and the changelog.
3. Run tests and verify installation on supported Android environments.
4. Commit the changes and publish a GitHub release with a matching tag, such as `v0.1.1`.
5. Check the [workflow run](https://github.com/ChrisAicher/ShizuPy/actions).
6. Verify that the new release appears on PyPI and installs in a separate environment.

For a local packaging check:

```bash
python -m pip install . build twine
python -m unittest discover -s tests -v
python -m build --outdir release-dist
python -m twine check --strict release-dist/*
```

Keep credentials out of source control.
