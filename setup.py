"""
DSDS — Data Structure Design Studio
Run: python -m dsds
"""

from setuptools import setup, find_packages

setup(
    name="dsds",
    version="0.1.0",
    description="Data Structure Design Studio — learn DS via engineering decisions",
    packages=find_packages(),
    python_requires=">=3.10",
    entry_points={
        "console_scripts": [
            "dsds=dsds.cli:main",
        ],
    },
    install_requires=[
        "fastapi>=0.110.0",
        "uvicorn[standard]>=0.27.0",
        "pydantic>=2.0",
    ],
    include_package_data=True,
    package_data={
        "dsds": ["web/static/*"],
    },
)
