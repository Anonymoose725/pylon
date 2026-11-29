# https://click.palletsprojects.com/en/stable/
import click
import json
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
        click.echo(f"{filepath} is not a valid directory.", err=True)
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
@click.option("--explain", is_flag=True, help="Generate LLM explanations for each finding, using surrounding context.") # explain flag calls LLM layer
@click.option("--provider", default="ollama", help="LLM provider for --explain: ollama (local, included), anthropic (requires [anthropic] extra), openai (requires [openai] extra), google (requires [google-genai] extra)")
@click.option("--format", "output_format", type=click.Choice(["text", "json"]), default="text", show_default=True, help="Output format for findings.")
def check(filepath, explain, provider, output_format):
    """Run all Pylon validation rules on the specified Python file or directory and print findings with LLM insight if explaining."""
    files = find_python_files(filepath)
    if output_format == "text":
        click.echo(f"Validating {len(files)} file(s)...")
    
    try:
        llm = get_provider(provider) if explain else None # dont fill if not explaining. here rather than in 'if explain' so it isnt recomputed
    except (ValueError, ImportError) as e:
        raise click.ClickException(str(e)) # carry raise as a click exception
    
    all_findings = []
    for file in files:
        for rule in ALL_RULES:
            # need source file as well as the finding
            findings = rule(str(file))
            for finding in findings:
                all_findings.append((file, finding)) # returning a zipped tuple for later report
            

    if output_format == "json":
        records = []
        for file, finding in sorted(all_findings, key=lambda pair: (str(pair[0]), pair[1].line)):
            record = {
                "file": str(file), "line": finding.line, "rule_id": finding.rule_id,
                "message": finding.message, "id": finding.id,
            }
            if explain:
                record["explanation"] = explain_finding(
                    finding, get_snippet(file, finding.line), llm
                )
            records.append(record)
        click.echo(json.dumps({"files_scanned": len(files), "findings": records}))
        if records:
            raise SystemExit(1)
        return

    if not all_findings: # if all_findings == []
        click.echo("No issues found! :)")
        return
    
    else: # all_findings != []
        for file, finding in sorted(all_findings, key=lambda pair: pair[1].line): # sorts by file by line number, with (file, _) used
            click.echo(f"{file}:{finding.line}: [{finding.rule_id}] {finding.message}")
            
            if explain: # employ the LLM layer!
                source_snippet = get_snippet(file, finding.line) # helper
            
                explanation = explain_finding(finding, source_snippet, llm)
                click.echo(f"   --> {explanation}")
        
    raise SystemExit(1)

if __name__ == "__main__":
    check()