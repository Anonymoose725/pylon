# https://click.palletsprojects.com/en/stable/
import click
import shutil
import textwrap
from pathlib import Path
from pylon_analyzer.rules.registry import ALL_RULES
from pylon_analyzer.ai.providers import get_provider
from pylon_analyzer.ai.explain import explain_finding
from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv(usecwd=True)) # use cwd to find envs

def find_python_files(filepath: str) -> list[Path]:
    """Find all python files in a directory and return as list[Path]"""
    p = Path(filepath)
    # check if path is valid
    if not p.exists():
        click.echo(f"{filepath} is not a valid directory.")
        return []

    if p.is_file() and p.suffix == ".py":
        return [p]  # singleton file to append
    if p.is_file():
        return []   # not a python file

    return list(p.rglob("*.py")) # recursively search the directory


def get_snippet(filepath: Path, finding_line, margin = 25) -> str:
    """Receive a file and line number for a known finding, grab surrounding `margin` lines of code, and return the snippet as a surrounding context"""
    with open(filepath) as f:
        all_lines = f.readlines()
        
    first = max(0, finding_line - margin - 1) # -1 for from-zero indexing
    last = min(len(all_lines), finding_line + margin)
    
    snippet_lines = []
    for i in range(first, last):
        line_num = i + 1
        prefix = "----> " if line_num == finding_line else "    "
        snippet_lines.append(f"{prefix}{line_num}: {all_lines[i]}")
    
    return "".join(snippet_lines) # concatenate lines from first to last and return as a new string

@click.command()
@click.argument("filepath")
@click.option("--explain", "--exp", is_flag=True, help="Generate LLM explanations for each finding, using surrounding context.") # explain flag calls LLM layer
@click.option("--provider", "--llm", default="ollama", help="LLM provider for --explain: ollama (local, included), anthropic (requires [anthropic] extra), openai (requires [openai] extra), google (requires [google-genai] extra)")
@click.option("--exclude", multiple=True, help="Selection of rules to exclude from investigation, listed by ID. To list available rules, do `pylon TODO")
def check(filepath, explain, provider, exclude):
    """
    Run validation rules on the specified Python file or directory and print findings with LLM insight if explaining.
    
    Inputs
    filepath:       path/to/files
    explain:        is_flag, whether to explain or not (True by default)
    provider:       provider of choice for LLM use (ollama by default)
    exlude:         tuple of rules by ID to exclude
    
    Outputs
    click command using the decorated function check() as a callback
    """
    files = find_python_files(filepath)
    click.echo(f"Validating {len(files)} file(s)...")
    
    try:
        llm = get_provider(provider) if explain else None # dont fill if not explaining. here rather than in 'if explain' so it isnt recomputed
    except (ValueError, ImportError) as e:
        raise click.ClickException(str(e)) # carry raise as a click exception
    
    rules_to_check = ALL_RULES - set(exclude) # click passes a tuple
    # TODO:
    # validate set of rules to exclude, throw an error if the rule doesnt exist
    # finish help hint for --exclude flag
    # from rich.console import Console, pip install rich
    # add rich spinning busy so the user can see clearly that processes are happening
    
    all_findings = []
    for file in files:
        for rule in rules_to_check:
            # need source file as well as the finding
            findings = rule(str(file))
            for finding in findings:
                all_findings.append((file, finding)) # returning a zipped tuple for later report
            

    if not all_findings: # if all_findings == []
        click.secho("No issues found! :)", fg="green")
        return
    
    else: # all_findings != []
        for file, finding in sorted(all_findings, key=lambda pair: pair[1].line): # sorts by file by line number, with (file, _) used
            click.echo(f"{file}:{finding.line}: [{finding.rule_id}] {finding.message}")
            
            if explain: # employ the LLM layer!
                source_snippet = get_snippet(file, finding.line) # helper
            
                explanation = explain_finding(finding, source_snippet, llm)
                format_explanation = textwrap.fill(
                    explanation,
                    width=shutil.get_terminal_size((80, 20)).columns, # get terminal width, with fallback of 80 columns,
                    initial_indent="  --> ",
                    subsequent_indent="      "
                )
                
                click.secho(f"{format_explanation}\n", fg="bright_green", italic=True)
                
    raise SystemExit(1)

if __name__ == "__main__":
    check()