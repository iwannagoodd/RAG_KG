from __future__ import annotations

from neo4j import GraphDatabase

from config import neo4j_config


class GraphData:
    """Neo4j graph database wrapper."""

    def __init__(self, uri, user, password):
        if not uri or not user:
            raise ValueError("Neo4j is not configured. Please set NEO4J_URI / NEO4J_USER / NEO4J_PASSWORD in .env")
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def execute_query(self, query) -> list:
        with self.driver.session() as session:
            # Neo4j v6 uses execute_read; keep backward compatibility with older driver.
            if hasattr(session, "execute_read"):
                nodes = session.execute_read(self.get_node, query)
            else:
                nodes = session.read_transaction(self.get_node, query)
        return nodes

    def execute_write(self, query, params=None) -> list:
        with self.driver.session() as session:
            payload = params or {}
            if hasattr(session, "execute_write"):
                result = session.execute_write(self._write_node, query, payload)
            else:
                result = session.write_transaction(self._write_node, query, payload)
        return result

    @staticmethod
    def get_node(tx, query):
        result = tx.run(query)
        return result.data()

    @staticmethod
    def _write_node(tx, query, params):
        result = tx.run(query, **params)
        return result.data()

    def schema_text(self, node_props, rel_props, rels) -> str:
        return f"""
This is the schema representation of the Neo4j database.
Node properties are the following:
{node_props}
Relationship properties are the following:
{rel_props}
The relationships are the following:
{rels}
"""

    def get_schema(self) -> str:
        print("loading graph schema")
        node_props = [el["output"] for el in self.execute_query(node_properties_query)]
        rel_props = [el["output"] for el in self.execute_query(rel_properties_query)]
        rels = [el["output"] for el in self.execute_query(rel_query)]
        schema = self.schema_text(node_props, rel_props, rels).replace("{", "<").replace("}", ">")
        print("finished")
        return schema


node_properties_query = """
CALL apoc.meta.data()
YIELD label, other, elementType, type, property
WHERE NOT type = "RELATIONSHIP" AND elementType = "node"
WITH label AS nodeLabels, collect({property:property, type:type}) AS properties
RETURN {labels: nodeLabels, properties: properties} AS output
"""

rel_properties_query = """
CALL apoc.meta.data()
YIELD label, other, elementType, type, property
WHERE NOT type = "RELATIONSHIP" AND elementType = "relationship"
WITH label AS nodeLabels, collect({property:property, type:type}) AS properties
RETURN {type: nodeLabels, properties: properties} AS output
"""

rel_query = """
CALL apoc.meta.data()
YIELD label, other, elementType, type, property
WHERE type = "RELATIONSHIP" AND elementType = "node"
RETURN "(:" + label + ")-[:" + property + "]->(:" + toString(other[0]) + ")" AS output
"""


if __name__ == "__main__":
    graph = GraphData(
        uri=neo4j_config.url,
        user=neo4j_config.username,
        password=neo4j_config.password,
    )
    print(graph.get_schema())
    graph.close()
