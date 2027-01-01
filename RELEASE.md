# Release checklist

The project is prepared for manual release. No CI publishing credentials are needed.

1. Confirm the licence and project name, including any naming or trademark concerns.
2. Create the intended GitHub repository and push the verified source.
3. Run the tests and build a clean set of distributions.
4. Test the wheel on Termux and Pydroid using an approved local status request.
5. Check the release metadata and upload a test release to TestPyPI if desired.
6. Publish the release to PyPI using the maintainer's authenticated account.
7. Verify installation in a separate Python environment.

With the packaging tools installed:

```bash
python -m pip install build twine
python -m unittest discover -s tests -v
python -m build --outdir release-dist
python -m twine check release-dist/*
```

Consult https://packaging.python.org/en/latest/tutorials/packaging-projects/
for the official publication procedure. Keep authentication credentials out of
source control.

The GitHub repository is https://github.com/ChrisAicher/ShizuPy. PyPI publication remains pending.
