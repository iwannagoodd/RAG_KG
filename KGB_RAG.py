from __future__ import annotations

import time

from config import neo4j_config
from graph_database import GraphData
from module import AnswerGenerator, CypherGenerator, CypherQuerier, Formatter, QueryRewriter


class KGB_RAG:
    def __init__(self):
        self.graph = GraphData(
            uri=neo4j_config.url,
            user=neo4j_config.username,
            password=neo4j_config.password,
        )

        self.query_rewriter = QueryRewriter()
        self.cypher_generator = CypherGenerator()
        self.cypher_querier = CypherQuerier(graph=self.graph)
        self.formatter = Formatter()
        self.answer_generator = AnswerGenerator()

    def chat(self, query, stream="no"):
        start = time.time()
        history = self.answer_generator.get_memory().get("history", "")
        query = self.query_rewriter.rewrite_query(query=query, history=history)
        print("query rewrite:", round(time.time() - start, 3), "s")

        start = time.time()
        cyphers = self.cypher_generator.generate_cyphers(query)
        print("cypher generate:", round(time.time() - start, 3), "s")
        print("cyphers:", cyphers)

        format_kg_results = ""
        if cyphers:
            start = time.time()
            kg_results = self.cypher_querier.kg_serach(cyphers)
            print("cypher query:", round(time.time() - start, 3), "s")
            print("kg_results:", kg_results)
            if kg_results:
                start = time.time()
                format_kg_results = self.formatter.kg_results_format(kg_results)
                print("format kg results:", round(time.time() - start, 3), "s")
                print("format_kg_results:", format_kg_results)

        answer = self.answer_generator.generate(
            query=query,
            kg_infomation=format_kg_results,
            stream=stream,
        )
        return answer

    def save_history(self, query, answer):
        self.answer_generator.save_memory(query=query, answer=answer)

    def refresh_history(self, k=5):
        self.answer_generator.refresh_memory(k=k)

    def change_model(self, llm, k=5):
        self.answer_generator = AnswerGenerator(llm=llm, k=k)
        self.formatter = Formatter(llm=llm)

    def change_limit(self, limit):
        self.cypher_generator.change_limit(limit=limit)


if __name__ == "__main__":
    kgb_rag = KGB_RAG()
    while True:
        query = input("input: ")
        res = kgb_rag.chat(query)
        print("output:", res, "\n")

