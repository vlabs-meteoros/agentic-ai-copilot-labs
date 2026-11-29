from kaveriask.llm import FakeLLM
from kaveriask.rag import KeywordRetriever, answer_question, build_messages


def test_the_knowledge_base_has_36_articles(articles):
    assert len(articles) == 36
    assert articles[0].id == "KB-001"


def test_keyword_retriever_finds_the_vpn_article(articles):
    hits = KeywordRetriever(articles).search("How do I connect to the VPN?", k=3)
    assert hits[0][0].id == "KB-001"
    assert len(hits) == 3


def test_prompt_has_rules_articles_and_question(articles):
    hits = KeywordRetriever(articles).search("annual leave days", k=2)
    messages = build_messages("How many days of annual leave?", hits)
    assert messages[0]["role"] == "system" and "ONLY" in messages[0]["content"]
    assert "[KB-013] Annual leave entitlement" in messages[1]["content"]
    assert messages[1]["content"].endswith("Question: How many days of annual leave?")


def test_answer_question_returns_answer_sources_and_model(articles):
    result = answer_question("How do I connect to the VPN?", KeywordRetriever(articles), FakeLLM(seconds=0))
    assert result["answer"].startswith("(fake model)") and "[KB-001]" in result["answer"]
    assert [s["id"] for s in result["sources"]][0] == "KB-001"
    assert result["provider"] == "fake"
