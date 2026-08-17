"""entry point of example app"""

from crew_ai_hitl_example.crew import build_crew


def run() -> None:
    """kicks off the crew"""
    prompt = input("Prompt: ")
    result = build_crew(prompt).kickoff()
    print("\n=== Final result ===")
    print(result)


if __name__ == "__main__":
    run()
