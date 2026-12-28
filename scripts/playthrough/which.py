"""Which save the scripts work on: `STORY_SAVE` (default data/allsides), served on `STORY_PORT` (default: its own).

Run by itself it prints them for the shell scripts, with where the save's files go in $SP: the first save's have
plain names (viewer.html, save.lock), any other's start with its own (shore_viewer.html).

Components
----------
- how: How do two worlds run side by side without getting in each other's way?
- how_parent: story_sim_starting_scenarios
"""
import os,shlex,sys
PORTS={"data/allsides":"8799","data/shore":"8798"}
SAVE=os.environ.get("STORY_SAVE") or "data/allsides"
PORT=os.environ.get("STORY_PORT") or PORTS.get(SAVE) or sys.exit(f"set STORY_PORT for {SAVE}")
def files(save):
    """The start of the paths of a save's own files in $SP.

    Components
    ----------
    - how: How are the files of one world kept apart from another's?
    """
    name=os.path.basename(save.rstrip("/"))
    return os.environ.get("SP","")+"/"+("" if name=="allsides" else name+"_")
if __name__=="__main__": print(f"export STORY_SAVE={shlex.quote(SAVE)} STORY_PORT={shlex.quote(PORT)} OUR={shlex.quote(files(SAVE))}")
