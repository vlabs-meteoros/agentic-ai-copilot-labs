# Capstone Project 01: AI-Powered Credit Limit Review System

## 1. Project Statement

Build an AI-powered application that reviews existing customer financial information, evaluates creditworthiness, and recommends suitable changes to existing credit limits.

The application must use two specialized AI agents:

- **Financial Analysis Agent:** Analyzes customer financial information, identifies trends, calculates relevant financial ratios, and highlights potential risks.
- **Credit Policy Agent:** Uses RAG to retrieve relevant credit policy information and evaluates customer eligibility.

Connect both agents through a multi-agent workflow to generate a final credit review with a recommendation to increase, maintain, reduce, or suspend the existing credit limit.

## 2. Requirements and Development

Use **GitHub Copilot in VS Code** throughout the project to plan, develop, test, and improve your application.

- Build both agents and connect them through a multi-agent workflow.
- Use synthetic customer financial data and fictional credit policy documents.
- Implement RAG for credit policy retrieval.
- Generate synthetic datasets using GitHub Copilot, covering different customer profiles, financial conditions, repayment histories, and risk levels.
- Explore GitHub Copilot Chat, Agent Mode, and other available modes and features.
- Use Copilot to generate code, debug issues, write tests, and improve your implementation.
- Generate a final credit limit recommendation with supporting explanations.

> [!TIP]
> Experiment with GitHub Copilot and try different prompts, modes, and agent capabilities. Explore different approaches to data generation and application development. You are encouraged to go beyond the basic requirements and build your own solution.

## 3. Capstone Project Structure

> [!NOTE]
> Replace `<assigned_number>` and `<name>` with your assigned number and name when creating the project folder.

Use the following structure as a reference:

```text
agenticuser<assigned_number>_<name>/
│
├── src/
├── data/
├── tests/
├── screenshots/
├── presentation/
│
├── README.md
├── requirements.txt
└── .env.example
```

> [!TIP]
> You have the flexibility to organize your project based on your implementation. Use the suggested structure as a starting point, then explore, customize, and extend it with additional folders and files such as `docs/architecture.md`, `docs/agents.md`, and `docs/workflow.md` as needed.

## 4. Azure AI Resource Configuration

Use the **same Azure AI resource and `gpt-4.1-mini` model deployment** configured during the previous days. Since this is a new capstone project, create a new `.env` file in your capstone project root.

If you still have the `.env` file from your previous day's project, copy the following four configuration values from it into the new `.env` file:

```env
AZURE_AI_ENDPOINT=https://agenticaicopilot-ai-sea.cognitiveservices.azure.com/
AZURE_AI_KEY=<KEY 1>
AZURE_AI_REGION=southeastasia
AZURE_OPENAI_DEPLOYMENT=gpt-4.1-mini
```

If your new capstone project's `.env` file is already configured with these four values, skip the following steps and proceed to Section 5. Deliverables & Submission Guidelines. Otherwise, follow the steps below to retrieve the credentials and configure your `.env` file.

### Retrieve the Azure AI Credentials

If you have lost the previous configuration or need to retrieve the credentials again, follow these steps (approximately 2 minutes).

1. In the VM browser, open [Azure Portal](https://portal.azure.com) and sign in using your lab account (`agentuserN@meteoros.ai`).
2. Search for `agenticaicopilot-ai-sea` in the top search bar and open the resource.
3. Verify that the resource belongs to `AgenticAICopilot_AI_Resources` in the Southeast Asia region.
4. Navigate to **Resource Management > Keys and Endpoint**.
5. Copy **KEY 1** and use the existing resource endpoint.

Create a `.env` file in your new capstone project root and add the following configuration:

```env
AZURE_AI_ENDPOINT=https://agenticaicopilot-ai-sea.cognitiveservices.azure.com/
AZURE_AI_KEY=<KEY 1>
AZURE_AI_REGION=southeastasia
AZURE_OPENAI_DEPLOYMENT=gpt-4.1-mini
```

Replace `<KEY 1>` with the actual key retrieved from the Azure portal.

> [!TIP]
> **Happy coding with GitHub Copilot!** Explore different prompts, modes, and agent capabilities while building your application. Once you have completed the implementation and verified that everything works, proceed to Section 5. Deliverables & Submission Guidelines to prepare your submission.

## 5. Deliverables & Submission Guidelines

Organize your project folder with the following deliverables:

- Complete Source code, including both AI agents and the multi-agent workflow.
- Synthetic customer financial datasets and fictional credit policy documents.
- `README.md` with setup and execution instructions.
- `.env.example` containing the four required environment variable names. Do not include your actual `.env` file or expose API keys.
- PPT explaining the project (**minimum 8 slides**), saved in the `presentation/` folder and covering:
  - Problem statement and proposed solution.
  - Application architecture.
  - AI agents and their responsibilities.
  - Multi-agent workflow.
  - Technology stack.
  - GitHub Copilot usage.
  - Application demonstration.
  - Testing.
- Screenshots showing the application output and overall project structure in VS Code. Save them in the `screenshots/` folder with descriptive filenames (e.g., `application-output.png`, `vscode-project-overview.png`).

**Submission Guidelines:**

- Use synthetic customer data and fictional credit policies only. Do not use real customer information.
- Ensure the application runs successfully before submission.
- Remove virtual environments and unnecessary files before submission.
- Do not commit your actual `.env` file to GitHub.
- Submit either the complete project folder or a ZIP archive, as instructed by the trainer.

> [!NOTE]
> The trainer will communicate the total project duration, submission deadline, submission location, and submission procedure during the session.
