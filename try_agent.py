"""Test the AI agent with your own key, then open the app.  Run: python try_agent.py (add --app to skip the test)"""
import getpass
import os
import subprocess
import sys

from openai import OpenAI, OpenAIError

from radar.agent import DEFAULT_URL


def main() -> int:
    url = os.environ.setdefault("RADAR_BASE_URL", DEFAULT_URL)
    key = os.environ.get("RADAR_API_KEY") or getpass.getpass("Paste your API key (it stays hidden), then press Enter: ").strip()
    try:
        models = sorted(m.id for m in OpenAI(api_key=key, base_url=url, timeout=30).models.list())
    except OpenAIError as e:
        print(f"Could not connect to {url}: {type(e).__name__}. Check the key and try again.")
        return 1
    for i, m in enumerate(models, 1):
        print(f"{i:3}. {m}")
    pick = input("Type the number of a chat model that supports tool calling: ").strip()
    if not pick.isdigit() or not 1 <= int(pick) <= len(models):
        print("That number is not in the list.")
        return 1
    # Kept in memory for this run only. Never written to a file.
    env = os.environ | {"RADAR_API_KEY": key, "RADAR_MODEL": models[int(pick) - 1]}
    if "--app" in sys.argv:  # skip the scoring and go straight to the app
        return subprocess.run([sys.executable, "-m", "streamlit", "run", "app.py"], env=env).returncode
    print("\nScoring the agent on 12 sprints. This makes paid API calls and can take a few minutes.\n")
    if subprocess.run([sys.executable, "-m", "evals.run", "--agent"], env=env).returncode:
        print("The test did not finish. The message above says why. Try another model from the list.")
        return 1
    if input("\nOpen the app now? (y/n) ").strip().lower() == "y":
        subprocess.run([sys.executable, "-m", "streamlit", "run", "app.py"], env=env)
    return 0


if __name__ == "__main__":
    sys.exit(main())
