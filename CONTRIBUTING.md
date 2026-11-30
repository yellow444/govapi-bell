# Contributing to GovAPI Bell

Bell accepts fixes, documentation and notification importers for a single organization. People and authorized coding agents can propose changes from a fork. The maintainer reviews the pull request. Contributions are submitted under [Apache-2.0](LICENSE) by a person or organization with the right to contribute them.

Write guides, interface text and release notes in English. When an official notice uses a local term, keep the original wording alongside an English explanation so readers can recognize it.

## A good first fix

If importing the same notice twice creates a duplicate, or a first-observed date appears as a provider decision date, make a small synthetic input that shows the problem. Include the expected event count and tell us what each timestamp represents. The [one-organization guide](SINGLE_ORGANIZATION.md) explains how to create and inspect a local archive.

1. Check the [open issues](https://github.com/yellow444/govapi-bell/issues) and work on a branch in your fork. For a new importer, link the official description of the event or receipt and identify the organization allowed to read it.
2. Run the affected test from the repository root. For a worked example, `python -m unittest discover -s tests -p "test_macao_dsal.py"` checks a repeat observation and a changed record behind the same alias. For a feed change, check that repeating the import preserves the original event and its time.
3. Open a pull request against `main`. Include the command, expected and actual results, and whether you used a fixture, public source, retained receipt or official TEST. Create synthetic inputs for public reports. Keep the original documents, account identifiers, secrets, databases and exports outside Git.

If access to a real mailbox or organization is required, record the operator role, environment, steps and expected result in the [human test queue](https://github.com/yellow444/govapi-core/blob/main/docs/project/HUMAN_TEST_QUEUE.md). Development and fixture checks can proceed while that test is deferred. For a country status reader or the read-only bot interface, see [GovAPI Core](https://github.com/yellow444/govapi-core/blob/main/CONTRIBUTING.md).
