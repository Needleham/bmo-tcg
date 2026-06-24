# How to Participate in the Pokémon Card AI Agent Development Tournament

By Gure (Last updated: June 18, 2026)

Pokémon Official is holding an AI agent development tournament for Pokémon card games. [Click here for an overview of the tournament](https://www.kaggle.com/competitions/pokemon-tcg-ai-battle), and [here is the Kaggle page](https://www.kaggle.com/competitions/pokemon-tcg-ai-battle). Within 24 hours of the start, more than 3,000 people have already participated, and X (Twitter) is also actively communicating with participants.

If you are interested in AI development or like Pokémon cards, why don't you take this opportunity to participate? In this article, we will explain the flow of how to submit AI agents and how to build a local competitive environment.

---

## Check the Submission Method

If you are participating in Kaggle for the first time, check the flow of the AI agent submission method to imagine the goal. Unless you set the setting to Public, your Notebook will not be displayed to others, so please feel free to try it. It's just sample code, so it's better not to press the last submit button.

1. Create an account on Kaggle.
2. Open the Kaggle page of the tournament.
3. Click **"Join Competition"** to authenticate your phone number.
4. Open the **"Code"** tab on the tournament page.
5. Click **"+ New Notebook"**.
6. Change the notebook name in the upper left to "Test", etc.
7. Delete existing cells.
8. Click **"+ Code"**, enter this code, and run it from the **Run Current Cell** button. It lists the contents of the Input on the right.

```python
from pathlib import Path
import glob
import os

sample_dirs = glob.glob("/kaggle/input/**/sample_submission", recursive=True)
print("Found sample_submission directories:")
for p in sample_dirs:
    print(" -", p)

assert sample_dirs, "No sample_submission directory found. Add the competition dataset from Add Input."
SAMPLE = Path(sample_dirs[0])

print("\nUsing:", SAMPLE)
print("\nFiles:")
for p in sorted(SAMPLE.rglob("*"))[:50]:
    print(p.relative_to(SAMPLE))
```

9. Click **"+ Code"**, enter this code, and run it from the **Run Current Cell** button. Confirm that the contents of the input `sample_submission` are copied to the `/kaggle/working/submission` directory in the Output on the right.

```python
from pathlib import Path
import shutil

WORK = Path("/kaggle/working/submission")
if WORK.exists():
    shutil.rmtree(WORK)
WORK.mkdir(parents=True)

# Copy official starter files
shutil.copy(SAMPLE / "main.py", WORK / "main.py")
shutil.copy(SAMPLE / "deck.csv", WORK / "deck.csv")
shutil.copytree(SAMPLE / "cg", WORK / "cg")

print("Created submission folder:")
for p in sorted(WORK.rglob("*"))[:50]:
    print(p.relative_to(WORK))
```

10. Click **"+ Code"**, enter this code, and run it from the **Run Current Cell** button. It will check if the files required for submission exist.

```python
import sys
sys.path.insert(0, str(WORK))

import main
import cg

print("main.py and cg imported successfully.")
```

11. Click **"+ Code"**, enter this code, and run it from the **Run Current Cell** button. Compress into a single file called `submission.tar.gz` for submission.

```python
import tarfile

SUBMISSION = Path("/kaggle/working/submission.tar.gz")
if SUBMISSION.exists():
    SUBMISSION.unlink()

with tarfile.open(SUBMISSION, "w:gz") as tar:
    tar.add(WORK / "main.py", arcname="main.py")
    tar.add(WORK / "deck.csv", arcname="deck.csv")
    tar.add(WORK / "cg", arcname="cg")

print("Created:", SUBMISSION)
print("Size:", SUBMISSION.stat().st_size, "bytes")
```

12. Click **"Save Version"** in the upper right corner. Confirm that **"Save & Run All (Commit)"** is selected and click **"Save"**.
13. After opening **"Your Work"** from the menu in the upper right corner, you will find this Notebook, and there is `submission.tar.gz` in the **Output** tab.
14. You can submit by clicking **"Submit to Competition"**. It's just sample code, so it's better not to submit it.

---

## Create a Local Match Environment

If you understand the flow to be submitted, build an environment to play against on your computer. If you make your own AI agent, let's fight with a sample AI agent for now.

Kaggle provides a Python Docker image, so we will utilize Docker.

### Prerequisites

- Install **Docker** and **Git** (default settings are fine).
- Open Docker and log in.

### Setup Steps

1. **Pull the Kaggle Python image:**

   ```bash
   docker pull gcr.io/kaggle-images/python
   ```

   This takes a long time because of the large size.

2. **Set up Kaggle API access:**

   Log in to Kaggle and open **"Your API Tokens"** from the menu. Click **"Generate New Token"**, then click **"Generate"** with the appropriate token name. Copy the code in "Or save it to ~/.kaggle/access_token" and run it in Git Bash.

3. **Create a directory for matches:**

   ```bash
   mkdir kaggle/ptcg-ai-battle
   cd kaggle/ptcg-ai-battle
   ```

4. **Create a Dockerfile:**

   ```dockerfile
   FROM gcr.io/kaggle-images/python:latest
   RUN python -m pip install \
       kaggle \
       kaggle-environments \
       pandas \
       tqdm \
       nbconvert \
       nbformat
   WORKDIR /work
   ```

5. **Build the Docker image:**

   ```bash
   docker build -t ptcg-kaggle .
   ```

6. **Create and launch a container:**

   ```bash
   MSYS_NO_PATHCONV=1 docker run -it \
       --name ptcg \
       -v "$PWD":/work \
       -v "$HOME/.kaggle":/root/.kaggle:ro \
       -w /work \
       ptcg-kaggle \
       bash
   ```

   > Exit the container with `exit`. Next time, restart with `docker start -ai ptcg`.

7. **Install required libraries (inside the container):**

   When the container starts and `/work#` is displayed, run:

   ```bash
   python -m pip install --upgrade --no-cache-dir pip
   python -m pip install --upgrade --no-cache-dir kaggle
   hash -r
   kaggle --version
   which -a
   ```

8. **Download the game data and sample AI agent:**

   (Run the provided download command from the competition.)

9. **Test the Cabt environment:**

   Create `smoke_test.py`:

   ```python
   from kaggle_environments import make

   print("Trying to construct cab environment...")
   env = make("cabt", debug=True)
   print("OK:", env.name)
   ```

   Run:

   ```bash
   python smoke_test.py
   ```

10. **Create `eval_round_robin.py`** and put the contents as specified by the competition (used to run match evaluations).

    If you specify parameters and execute `eval_round_robin.py`, the matches for the specified number of times will be played. In the following example, we play a total battle on all decks, and each match will perform a first attack and a back attack 50 times each:

    ```bash
    python eval_round_robin.py \
        --agents-dir agents \
        --games-per-seat 50 \
        --out-dir runs/sample_agents_50x \
        --workers 4 \
        --chunk-size 50 \
        --reuse-agents
    ```

    - `workers` is the number of parallel processing processes. It is safe to keep the number of cores in the CPU.
    - Even if you force quit with Ctrl+C, you can restart from the chunk in the middle.

    The match results are saved in the `runs` directory.

---

## Notes

- The submission must consist of exactly three components:
  - `main.py` — Your agent logic
  - `deck.csv` — Your deck configuration
  - `cg/` — The official game engine directory (copied as-is)
- The archive must be `submission.tar.gz` with no directory nesting.
