# capataz-suite

**English** · [Español](README.es.md)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25689608.svg)](https://doi.org/10.5281/zenodo.25689608)

A team of AI agents that codes in batches, run by a program that uses no AI. You make the request and approve the result; the *capataz* (Spanish for "foreman") hands out the tasks, tests them, sends them to review and keeps you posted.

**Want to use it?** Follow the step-by-step guide, in Spanish: [De cero a tu primer lote](docs/inicio.md).

<img src="docs/imagenes/en/oficina.png" alt="Pixel-art office where each agent is a character: two are coding, one is reviewing, the foreman is coordinating and the rest are on a break" width="760">

*The office, one of the four parts. Every name, project and model in the images is made up.*

> **Note:** the text in these images was translated for this page. The app itself, its code and the rest of the docs are in Spanish.

## The problem and the idea

A powerful coding assistant writes good code, but it spends its quota on everything: planning, writing, testing and fixing. Smaller, cheaper models can handle a small task, but they fail more often and shouldn't be trusted when they say they're done.

The idea is to split the roles, as on a building site:

- The most capable model **only plans**.
- Cheaper models **write the code**, in small, well-described tasks.
- **A different model reviews** each task.
- The one in charge is an **ordinary program** with fixed rules. It doesn't get tired, doesn't improvise and uses no tokens.

## How it works

```mermaid
flowchart LR
    A[You ask] --> B[Claude Code<br>plans the batch]
    B --> C{{Capataz<br>no AI}}
    C --> D[Worker<br>writes code]
    D --> E[Gate<br>rules and tests]
    E --> F[Reviewer<br>another model]
    F -- rejected --> D
    F -- approved --> G[Batch branch]
    G --> H[You merge]
```

1. You write what you want in plain language. Claude Code turns it into a batch of tasks, each with its acceptance criteria.
2. The capataz gives each task to a *worker*, which works in a separate folder with no keys and no access to the repository.
3. The gate checks, without AI, that no tests were deleted or weakened, and runs the test suite in a sandbox with no network.
4. A reviewer approves or rejects, giving a reason. It is a different model from the one that wrote the code, as long as the team has one. If it rejects, the worker tries again; after two failures (configurable) the task is escalated to you and Claude.
5. When the batch ends, the capataz pushes a branch. Nothing reaches the main branch unless you merge it.

If a model runs out of quota or stops responding, its backup takes over. If there are none left, the batch pauses and asks you on Telegram what to do. After a power cut, it picks up where it left off.

## The parts

| Folder | What it is |
| --- | --- |
| [`capataz/`](capataz) | The program in charge: batches, gate, review, backups, notifications. Includes the web **configurator** |
| [`monitor/`](monitor) | Read-only page: who is working on what, history, tokens and performance by model |
| [`oficina/`](oficina) | The agents as characters in a 16-bit office, with a private version and one you can publish |

The capataz and the monitor use only the Python standard library; the office is plain HTML, CSS and JavaScript. There is nothing to install with pip or npm to run them.

<table>
<tr>
<td width="50%" valign="top"><b>Configurator</b>: workers, backups, reviewers and batches.<br><img src="docs/imagenes/en/configurador.png" alt="Configurator: two workers, each with its main agent and its backups"></td>
<td width="50%" valign="top"><b>Monitor</b>: who has the baton right now.<br><img src="docs/imagenes/en/monitor.png" alt="Monitor: three workers at work, one busy reviewer and the progress of a batch"></td>
</tr>
</table>

## Try it in a minute

You need Python 3.11 or newer. No Raspberry Pi, keys or accounts required.

```
git clone https://github.com/ckomiya/capataz-suite
cd capataz-suite
python3 demo.py
```

On Windows, `python demo.py`. Open the addresses it prints: the monitor and both offices move on their own, with made-up batches. **No models are running**: the program writes the same files the capataz would write. The configurator is not part of the demo.

## Measured results

The same job was done with Claude Code alone and with the capataz, comparing how much Claude quota each one used.

| Job | Claude alone | With capataz | Usage |
| --- | --- | --- | --- |
| Small: 5 commands | 108,233 | 110,599 | 102%, no savings |
| Large: code reorganization and 3 features | 206,674 | 129,341 | 63%, saves 37% |

In weighted tokens: input + 5 × output + 0.1 × cache read + 1.25 × cache write. The workers and reviewers were free models. **This is a single run per side**, so treat it as a hint, not as proof. Planning costs almost the same whatever the job, so the capataz only pays off when coding the job costs a good deal more than describing it. It is also slower: in one comparison it took about 25 minutes versus 5.

## Real installation

```
cd capataz-suite/capataz
sudo sh instalar.sh
```

The installer checks the system and asks about your project before changing anything. It then creates its own users, downloads OpenCode, generates the internal keys without showing them, installs the capataz, the configurator, the monitor and the office, and tells you where to paste the project key on GitHub. Running it again updates everything and keeps your keys and settings; `sudo sh instalar.sh --comprobar` only checks. Its messages are in Spanish.

**It is experimental.** What has been tested:

| Where | What |
| --- | --- |
| Clean machines with Ubuntu 24.04, x64 and ARM | Installing from scratch, installing again, a batch with a simulated agent and reinstalling the worker, without monitor or office |
| Clean container with Ubuntu 24.04, x64 | The same, with monitor and office |
| The author's Raspberry Pi, set up step by step | Daily use with real models |

**Not tested:** the installer on a clean Raspberry Pi, and a batch with real models after installing this way. It asks for administrator rights: read it before running it, and don't use it on a machine that holds other important things.

You need:

- A Raspberry Pi or another machine with 64-bit Linux, systemd and Python 3.11 or newer, powered on while the batch runs.
- Claude Code, for planning.
- A Python project with pytest, or a JavaScript one with Node and no npm packages, on GitHub, with its main branch protected.
- Optional: Kilo, for more backups.
- Optional: a Telegram bot for notifications, and Tailscale to see the monitor from elsewhere.

In Spanish: [your first batch, step by step](docs/inicio.md), [how to use it](docs/uso.md), [how to publish the office](docs/oficina.md) and [what the capataz writes and the monitor reads](monitor/docs/pizarra.md).

## Models and responsibility

The capataz comes with no models and no accounts. **You choose the providers, and you are responsible** for following their terms, for what they cost and for the code you send them.

- **For real work, use paid models**, or ones whose terms clearly allow it. This matters most for client work and private code.
- **The example settings use free models**, meant for trying it out with code you don't mind sharing. They may store what they receive, their quotas run out, and they change or disappear without notice.
- **A backup should come from a different provider.** Backups keep a batch moving when a service fails or your quota runs out. Don't use several accounts or machines to get around one service's limits.
- **The architecture was tested with free models**, on the author's own projects. The configurator lets you pick paid ones, but they have had little testing.

## Limits

- It works for Python projects with pytest. It also runs [JavaScript tests with Node](docs/inicio.md#otros-lenguajes), without npm packages: so far that has been tested with one small batch.
- Tests run with no network and no browser, so nobody checks how a page looks.
- The reviewer is also a model and can be wrong. The final review is yours.
- It is experimental and comes with no support and no warranty.

## License and author

Made by Christian Komiya, with help from Claude Code. [MIT License](LICENSE).

To cite it, use [CITATION.cff](CITATION.cff) or its DOI on Zenodo: [10.5281/zenodo.25689608](https://doi.org/10.5281/zenodo.25689608).

Development happens elsewhere and each finished version is published here, so pull requests and issues are not accepted. Changes are listed in [CHANGELOG.md](CHANGELOG.md), in Spanish.
