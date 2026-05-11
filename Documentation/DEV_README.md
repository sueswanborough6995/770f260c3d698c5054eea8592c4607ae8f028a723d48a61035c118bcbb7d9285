# Environment Setup

This project requires a Python environment managed by **Anaconda** or **Miniconda**. Please follow the steps below to set up your environment.

### 1. Install Anaconda or Miniconda

- **Anaconda:**  
  Download and install from [https://www.anaconda.com/products/distribution](https://www.anaconda.com/products/distribution)

- **Miniconda:**  
  Download and install from [https://docs.conda.io/en/latest/miniconda.html](https://docs.conda.io/en/latest/miniconda.html)

### 2. Create the Conda Environment

Make sure you are in the directory where *environment.yaml* is located. You can find the file in the *dev/* directory of this repository.

Run this command in a terminal shell:
```bash
conda env create -f environment.yaml
```

### 3. Activate the Environment
```bash
conda activate automated_pcr
```

### 4. Verify Installation
Check that the packages match the ones in *environment.yaml*.
```
conda list
```

### 5. Updating the Environment
If the environment.yaml file changes, update your environment with:
```bash
conda env update -f environment.yaml --prune
```
# Build the Tool
To build the automation tool, first make sure that [pyinstaller](https://pyinstaller.org/en/stable/) is installed in your environment and the *'PCR Validation.spec'* file is in your directory.

Then, run the following command in a terminal shell:
```bash
pyinstaller "PCR Validation.spec" --distpath ./Release/RELEASE_VERSION_HERE
```

Note: Within the *'PCR Validation.spec'* file, make sure that you have the following list in 'hiddenimports'. Copy and paste this in if you do not have this list.

```
['sqlglot.dialects.athena', 'sqlglot.dialects.bigquery', 'sqlglot.dialects.clickhouse', 'sqlglot.dialects.databricks', 'sqlglot.dialects.doris', 'sqlglot.dialects.dremio', 'sqlglot.dialects.drill', 'sqlglot.dialects.druid', 'sqlglot.dialects.duckdb', 'sqlglot.dialects.dune', 'sqlglot.dialects.exasol', 'sqlglot.dialects.fabric', 'sqlglot.dialects.hive', 'sqlglot.dialects.materialize', 'sqlglot.dialects.mysql', 'sqlglot.dialects.oracle', 'sqlglot.dialects.postgres', 'sqlglot.dialects.presto', 'sqlglot.dialects.prql', 'sqlglot.dialects.redshift', 'sqlglot.dialects.risingwave', 'sqlglot.dialects.singlestore', 'sqlglot.dialects.snowflake', 'sqlglot.dialects.spark', 'sqlglot.dialects.spark2', 'sqlglot.dialects.sqlite', 'sqlglot.dialects.starrocks', 'sqlglot.dialects.tableau', 'sqlglot.dialects.teradata', 'sqlglot.dialects.trino', 'sqlglot.dialects.tsql']
```
