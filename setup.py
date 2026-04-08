from setuptools import find_packages, setup


setup(
    name="kgb-rag-agent",
    version="0.2.0",
    description="KGB-RAG unified local agent service",
    packages=find_packages(include=["src", "src.*"]),
    install_requires=[
        "fastapi",
        "uvicorn",
        "click",
        "python-dotenv",
    ],
    entry_points={
        "console_scripts": [
            "text2sql=src.cli.main:cli",
        ]
    },
)

