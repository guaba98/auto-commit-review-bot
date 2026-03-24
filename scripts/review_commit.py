import os
import subprocess
from openai import OpenAI


def run_git_command(cmd: list[str]) -> str:
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        check=True
    )
    return result.stdout.strip()


def get_latest_commit_info() -> tuple[str, str]:
    commit_sha = run_git_command(["git", "rev-parse", "HEAD"])
    commit_message = run_git_command(["git", "log", "-1", "--pretty=%B"])
    return commit_sha, commit_message


def get_latest_diff() -> str:
    # push 기준으로 직전 커밋과 현재 커밋 차이
    return run_git_command(["git", "diff", "HEAD~1", "HEAD"])


def build_prompt(commit_sha: str, commit_message: str, diff_text: str) -> str:
    return f"""
    
You are a senior code reviewer.

Analyze this latest commit and return the result in Korean.

Please provide:
1. 변경 요약 (3~5줄)
2. 잠재 리스크 (있으면 구체적으로)
3. 개발자 조언 (테스트/확인 포인트 포함)

Commit SHA:
{commit_sha}

Commit Message:
{commit_message}

Git Diff:
{diff_text[:12000]}
""".strip()


def main():
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set.")

    client = OpenAI(api_key=api_key)

    commit_sha, commit_message = get_latest_commit_info()
    diff_text = get_latest_diff()

    if not diff_text.strip():
        result_text = "변경된 diff가 없습니다."
    else:
        prompt = build_prompt(commit_sha, commit_message, diff_text)

        response = client.responses.create(
            model="gpt-5.4-mini",
            input=prompt
        )

        result_text = response.output_text

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as f:
            f.write("# AI Commit Review\n\n")
            f.write(f"- Commit: `{commit_sha}`\n")
            f.write(f"- Message: {commit_message}\n\n")
            f.write(result_text)
            f.write("\n")
    else:
        print(result_text)


if __name__ == "__main__":
    main()