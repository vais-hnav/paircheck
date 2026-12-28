# Paircheck

A small, offline regression checker for binary decisions. A candidate can fix one failure and introduce another while the headline rate stays flat. Paircheck identifies which input broke, checks whether each system got the original right, and reports performance on a shared set of rewrites.

Runs on Python 3.10+ with the standard library. No service, model, credentials or installation required.

![Filtering a regression and a fix in the synthetic routing audit](docs/demo.gif)

## Explore locally

Download and extract the repository or clone it. Open **viewer.html** directly in your browser. Select **Regression** to isolate the newly broken input. To explore your own comparison, choose **Open report JSON** and select the output of the final command below. The report stays in the tab.

```mermaid
flowchart LR
  A[Binary decision logs] --> B[Validate IDs and labels]
  B --> C[Score rewrites]
  C --> D[Shared eligibility]
  C --> E[Compare decisions]
  E --> F[CI exit code]
  E --> G[Offline viewer]
```

## Run the synthetic example

```sh
python3 -m unittest -v
python3 paircheck.py examples/tool-routing.json
python3 paircheck.py examples/tool-routing.json --compare current candidate --out report.json
```

The example represents a routing decision about whether to call a tool. A draft-only request should stay local. An inventory lookup needs a read. Both systems make one new mistake in four rewrites. The candidate fixes a polite inventory request and incorrectly chooses a tool on a compressed draft request. The final command therefore exits 1. The output path must be new.

| Exit with --compare | Meaning |
|---|---|
| 0 | All inputs present, no newly wrong responses |
| 1 | At least one regression |
| 2 | Incomplete comparison or invalid invocation, input or output |

The comparison includes originals and every variant independently. A fix cannot cancel a regression. If any decision is missing, a comparison exits 2 and reports any other observable changes. A passing run can still contain shared mistakes.

## Input and integration

The JSON fixture is the full input contract. Each case has a unique ID, one expected Boolean and one decision per method per input. The original and variants must have the same intended decision. Use null for failed or absent judgments. Missing keys, duplicates, numbers and Boolean-like strings are invalid. The caller maps traces to the binary decision of interest and is responsible for matching identical inputs across methods.

```python
import json
from pathlib import Path
from paircheck import audit, regressions

data = json.loads(Path("examples/tool-routing.json").read_text())
report = audit(data)
changes = regressions(report, "current", "candidate")
print([(row["id"], row["variant"], row["kind"]) for row in changes])
```

## Reading a report

| Field | Interpretation |
|---|---|
| by_method | All transitions for each method, including missing pairs, repairs and persistent errors |
| matched | Original correct and variant observed for every method |
| by_variant | Method-specific counts by variant |
| leave_one_out | Shared comparison with every variant of one case removed in turn |
| originals, pairs | Individual outcomes and shared eligibility |
| changes | Direct comparison of a named method pair in CLI comparison mode |

A new error is a correct original followed by an incorrect variant. Lost and gained describe the change from true to false or false to true. The rate divides new errors by usable pairs with correct originals. It is null for a zero denominator. Repairs start with an incorrect original and end correct. A persistent error is wrong twice.

Shared eligibility depends on the entire method list. Different lists can yield different populations. Variants reuse a source, so pair counts are descriptive and dependent. A semantic change can invalidate the common reference. This checker evaluates recorded decisions and cannot judge whether a rewrite preserved meaning.
