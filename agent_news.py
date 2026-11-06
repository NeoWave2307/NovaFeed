import os
from dotenv import load_dotenv
from crewai import Agent, Crew, Process, Task, LLM

load_dotenv()

# 1. Configure your LLM using your Gemini key (via gemini-2.5-flash or gemini-flash-latest)
# CrewAI natively supports Gemini when prefixed with 'gemini/'
gemini_llm = LLM(
    model="gemini/gemini-flash-latest",
    api_key=os.getenv("GEMINI_API_KEY")
)

# Alternatively, if you want to use Groq for an agent, you can do:
# groq_llm = LLM(model="groq/llama-3.1-8b-instant", api_key=os.getenv("GROQ_API_KEY"))

# 2. Define Specialized Agents
researcher = Agent(
    role="AI Research Scout",
    goal="Identify and outline major breaking artificial intelligence developments, model releases, and trending open-source frameworks.",
    backstory=(
        "You are an expert technical researcher tracking GitHub trending repositories, "
        "arXiv preprints, and developer ecosystems. You excel at filtering out marketing noise "
        "to find what actually matters to engineers."
    ),
    verbose=True,
    llm=gemini_llm
)

editor = Agent(
    role="Senior Technical Editor",
    goal="Synthesize raw research notes into a clean, highly structured, and impactful daily news digest.",
    backstory=(
        "You are a meticulous technical editor for a premier AI publication. "
        "You write crisp, punchy two-sentence summaries, assign accurate impact ratings (1-10), "
        "and structure technical facts logically for fast reading."
    ),
    verbose=True,
    llm=gemini_llm
)

# 3. Define Tasks for the Agents
research_task = Task(
    description=(
        "Scan the current landscape for recent advancements in AI agents, "
        "open-source LLM releases, or developer tooling. "
        "List 3 prominent developments with brief bullet points of what they are."
    ),
    expected_output="A bulleted list of 3 major AI developments with raw details.",
    agent=researcher
)

editing_task = Task(
    description=(
        "Take the research provided by the AI Research Scout. Format each item into a polished news entry "
        "containing: a clean title, a strict 2-sentence summary, an assigned category "
        "(Model Release, Research, or Tooling), and a signal score from 1 to 10."
    ),
    expected_output="A polished markdown news digest formatted with titles, 2-sentence summaries, categories, and signal scores.",
    agent=editor
)

# 4. Assemble the Crew and Kickoff
news_crew = Crew(
    agents=[researcher, editor],
    tasks=[research_task, editing_task],
    process=Process.sequential,  # Researcher runs first, output flows automatically to the editor
    verbose=True
)

if __name__ == "__main__":
    print("Starting CrewAI News Pipeline Run...")
    result = news_crew.kickoff()
    print("\n\n########################################")
    print("FINAL CREW OUTPUT:")
    print("########################################\n")
    print(result)