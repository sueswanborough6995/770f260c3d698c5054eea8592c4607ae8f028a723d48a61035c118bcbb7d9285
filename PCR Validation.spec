# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['PCR_GUI.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=['sqlglot.dialects.athena', 'sqlglot.dialects.bigquery', 'sqlglot.dialects.clickhouse', 'sqlglot.dialects.databricks', 'sqlglot.dialects.doris', 'sqlglot.dialects.dremio', 'sqlglot.dialects.drill', 'sqlglot.dialects.druid', 'sqlglot.dialects.duckdb', 'sqlglot.dialects.dune', 'sqlglot.dialects.exasol', 'sqlglot.dialects.fabric', 'sqlglot.dialects.hive', 'sqlglot.dialects.materialize', 'sqlglot.dialects.mysql', 'sqlglot.dialects.oracle', 'sqlglot.dialects.postgres', 'sqlglot.dialects.presto', 'sqlglot.dialects.prql', 'sqlglot.dialects.redshift', 'sqlglot.dialects.risingwave', 'sqlglot.dialects.singlestore', 'sqlglot.dialects.snowflake', 'sqlglot.dialects.spark', 'sqlglot.dialects.spark2', 'sqlglot.dialects.sqlite', 'sqlglot.dialects.starrocks', 'sqlglot.dialects.tableau', 'sqlglot.dialects.teradata', 'sqlglot.dialects.trino', 'sqlglot.dialects.tsql'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='PCR Validation',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
