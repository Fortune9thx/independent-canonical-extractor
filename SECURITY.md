# Security

## Threat model

See [docs/DESIGN.md](docs/DESIGN.md#6-threat-model) for the full threat model: prompt injection via fetched evidence, state changes without real evidence, adversarial/malformed model output, unbounded cost/latency, and malformed input — and exactly how each is closed or bounded.

## Reporting a vulnerability

If you find a security issue in this contract, please open a GitHub issue on this repository describing the problem. Do not include exploit code targeting live deployments in a public issue — describe the class of vulnerability and its impact, and a fix will be coordinated privately if needed.

## Scope

This contract has no admin keys, no upgradeability, and no privileged roles — `extract` is callable by anyone, and every stored record is derived entirely from independently-verified consensus over live evidence. There is no path by which a single party (including the contract deployer) can unilaterally write or alter stored extraction data.
