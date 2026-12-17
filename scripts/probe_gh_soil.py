"""Probe GitHub repositories for Soil Health Card API details and AP village/soil data."""
import requests

def gh_tree(owner_repo):
    r = requests.get(f"https://api.github.com/repos/{owner_repo}/git/trees/main?recursive=1", timeout=15)
    if r.status_code != 200:
        r = requests.get(f"https://api.github.com/repos/{owner_repo}/git/trees/master?recursive=1", timeout=15)
    print(f"=== {owner_repo} ({r.status_code}) ===")
    if r.status_code == 200:
        paths = [x["path"] for x in r.json().get("tree", [])]
        for p in paths[:40]:
            print(" ", p)
        print(f"Total entries: {len(paths)}")

gh_tree("google-research-datasets/india-soil-health-card")
gh_tree("mchittineni/india-village-finder")
