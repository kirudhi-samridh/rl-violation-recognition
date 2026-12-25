"""Pinned sources and shared constants."""
BASE = "Qwen/Qwen3-4B"
BASE_REV = "1cfa9a7208912126459214e8b04321603b3df60c"  # revision named in the adapters' config
RELEASE = "yelarys/rh-interventions"
RELEASE_REV = "96be4b3969ab083fea763a2aac937166efc628b8"
SPLIT_SEED = 20261225
N_PUZZLES = 200


def adapter_path(name):
    """'cheat1-200' -> ordinary_rl seed 1 step 200; 'control2-50' -> shaping_probe seed 2 step 50."""
    run, step = name.split("-")
    folder = {"cheat": "ordinary_rl", "control": "shaping_probe"}[run[:-1]]
    return f"forbidden_file_task/{folder}/seed{int(run[-1])}/adapter_step{int(step)}"
