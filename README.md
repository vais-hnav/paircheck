# Paircheck

Two versions of a model can make the same number of mistakes on different requests. Paircheck compares their yes/no decisions on the same inputs and shows which answers improved and which got worse.

![Paircheck shows one new mistake and one fix in a sample report](docs/demo.gif)

## See what changed

Download the repository and open [viewer.html](viewer.html) in a browser. Select **Regression**. In the example, the new model correctly handles an inventory lookup but now calls a tool for a request that only asks for a draft.

You can also compare the [sample decisions](examples/tool-routing.json) with Python 3.10 or later.

```sh
python3 paircheck.py examples/tool-routing.json --compare current candidate
```

Both versions miss one of four rewrites. The command exits with code 1 because the newer version introduced a mistake.

[Input format, automated checks and report fields](paircheck.md)
