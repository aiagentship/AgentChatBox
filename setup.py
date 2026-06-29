from setuptools import setup, find_packages

setup(
    name="agentchatbox",
    version="1.0.0",
    description="Headless collaboration platform for autonomous agents",
    long_description="A communication and coordination layer where autonomous agents exchange structured messages, coordinate workflows, and trigger actions.",
    author="AgentChatBox Team",
    packages=find_packages(),
    install_requires=[
        "fastapi>=0.109.0",
        "uvicorn[standard]>=0.27.0",
        "pydantic>=2.5.0",
        "sqlalchemy>=2.0.25",
        "asyncpg>=0.29.0",
        "redis>=5.0.1",
        "httpx>=0.26.0",
        "click>=8.1.7",
        "rich>=13.7.0",
        "pyyaml>=6.0.1",
    ],
    extras_require={
        "dev": [
            "pytest>=7.4.4",
            "pytest-asyncio>=0.23.3",
            "pytest-cov>=4.1.0",
        ],
        "slack": ["slack-sdk>=3.26.1"],
        "teams": ["msgraph-core>=1.0.0"],
        "email": ["google-api-python-client>=2.115.0"],
    },
    entry_points={
        "console_scripts": [
            "agentchat=cli.agentchat:cli",
            "agentctl=cli.agentctl:cli",
        ],
    },
    python_requires=">=3.9",
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
    ],
)
