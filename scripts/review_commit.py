import os
import subprocess
from openai import OpenAI, RateLimitError, APIError, APIConnectionError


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
    return run_git_command(["git", "diff", "HEAD~1", "HEAD"])


def build_prompt(commit_sha: str, commit_message: str, diff_text: str) -> str:
    trimmed_diff = diff_text[:12000]

    return f"""
You are a senior code reviewer for a personal project.

Analyze the latest commit and write the result in Korean.

Output format:
## 변경 요약
- bullet list 3~5개

## 잠재 리스크
- bullet list
- 리스크가 없으면 "큰 리스크는 보이지 않음"이라고 작성

## 확인 및 조언
- bullet list
- 테스트하면 좋은 항목도 포함

Review focus:
- correctness
- regression risk
- edge cases
- maintainability

Commit SHA:
{commit_sha}

Commit Message:
{commit_message}

Git Diff:
{trimmed_diff}
""".strip()


def write_summary(commit_sha: str, commit_message: str, result_text: str) -> None:
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")

    content = []
    content.append("# AI Commit Review\n")
    content.append(f"- Commit: `{commit_sha}`\n")
    content.append(f"- Message: {commit_message}\n\n")
    content.append(result_text)
    content.append("\n")

    final_text = "".join(content)

    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as f:
            f.write(final_text)
    else:
        print(final_text)


def main():
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set.")

    commit_sha, commit_message = get_latest_commit_info()
    diff_text = get_latest_diff()

    if not diff_text.strip():
        write_summary(commit_sha, commit_message, "변경된 diff가 없습니다.")
        return

    client = OpenAI(api_key=api_key)
    prompt = build_prompt(commit_sha, commit_message, diff_text)

    try:
        response = client.responses.create(
            model="gpt-5.4-mini",
            input=prompt
        )
        result_text = response.output_text

    except RateLimitError as e:
        result_text = f"""## 오류
OpenAI API 호출 실패

원인 후보:
- billing 미활성
- 사용량 한도 초과
- 계정/프로젝트 제한

상세:
{e}
"""
    except APIConnectionError as e:
        result_text = f"""## 오류
OpenAI API 연결 실패

상세:
{e}
"""
    except APIError as e:
        result_text = f"""## 오류
OpenAI API 서버 오류

상세:
{e}
"""
    except Exception as e:
        result_text = f"""## 오류
알 수 없는 예외 발생

상세:
{e}
"""

    write_summary(commit_sha, commit_message, result_text)


if __name__ == "__main__":
    main()