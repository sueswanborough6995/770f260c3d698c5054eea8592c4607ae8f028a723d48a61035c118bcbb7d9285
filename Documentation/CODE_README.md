# CODE_README.md

## Overview

This codebase is a tool for validating PCRs (Production Change Requests) by running a series of business rule and data quality checks on SQL scripts.  
It provides both a GUI and command-line interface.  
The core logic is in Python, with a Tkinter GUI front-end.

**This file should be kept up to date as the code evolves.** If you add a new major validation section or helper module, add a note here!

---

## High-Level Code Flow

The main flow, from user action to validation, is as follows:

```
PCR_GUI (Tkinter interface)
    └── on_submit()
      └── validate_pcrs()
            └── PCR_Sender.run()
                └── build_pcr_list()
                └── validate()  (calls for each PCR)
                    └── PCR_Receiver.process_pcr()
                        └── [core validation logic, statement parsing, error/warning counting]
```

- **PCR_GUI**: Handles user input and displays results.
- **PCR_Sender**: Orchestrates validation for one or more PCRs.
- **PCR_Receiver**: Contains the main validation logic (process_pcr).

---

## Main Components

### 1. PCR_GUI (User Interface)
- **File:** PCR_GUI.py
- **Class:** PCR_GUI
- **Main entry:** on_submit()
- **Responsibility:** Handles user input, triggers validation, and displays results.
- **How it works:** When the user clicks "Submit", on_submit() is called, which starts validation in a background thread (so the GUI stays responsive).

### 2. PCR_Sender (Validation Orchestration)
- **File:** PCR_Sender.py
- **Main entry:** `run(user_input, use_test_env, allowed_schema)`
- **Responsibility:** Determines which PCRs to validate (single, list, or from a folder), calls validation for each, and aggregates results.

### 3. PCR_Receiver (Core Validation)
- **File:** PCR_Receiver.py
- **Main function:** `process_pcr(file_or_ritm, test_env_bool, allowed_schema)`
- **Responsibility:** Performs all validation logic for a single PCR, including:
    - Loading SQL (from file or ServiceNow)
    - Parsing and cleaning SQL
    - Extra ServiceNow Field checking
    - General line-by-line checks (e.g., comments, missing slashes)
    - Statement-by-statement parsing (INSERT/UPDATE/DELETE/DDL)
    - Column-level validation (business rules, date formats, etc.)
    - Logging errors and warnings

---

## Key Validation Steps (in process_pcr)

- **Load PCR SQL:** From file or ServiceNow API.
- **Pre-Checks:** Inline comments, missing slashes, required statements.
- **Parse SQL Statements:** Using sqlparse and sqlglot.
- **Main Validation Loop:** For each statement:
    - Determine type (INSERT, UPDATE, DELETE, CREATE, ALTER, etc.)
    - Apply general and type-specific checks.
    - Validate table/column names and values according to business rules.
    - Log errors/warnings with details.
- **Output:** Writes a detailed log file per PCR, and returns a summary (PASS/REVIEW/FAIL).

---

## Where to Look for What

| Task/Logic Area                  | File & Location                              |
|----------------------------------|----------------------------------------------|
| GUI logic                        | PCR_GUI.py (PCR_GUI class)               |
| Validation orchestration         | PCR_Sender.py (run, build_pcr_list, validate) |
| Single PCR validation (core)     | PCR_Receiver.py (process_pcr)            |
| Constants and regex patterns     | PCR_Receiver_Constants.py                  |
| ServiceNow API connection        | PCR_Connector_ServiceNow.py                |

---

## Common Developer Tasks

- **To add a new validation rule:**  
  Edit or extend the relevant section in process_pcr (look for section headers in the function for INSERT, UPDATE, DELETE, etc.).

- **To change GUI text or layout:**  
  Edit PCR_GUI.py.

- **To change how PCRs are loaded or listed:**  
  Edit PCR_Sender.py (build_pcr_list).

- **To add/modify constants or regexes:**  
  Edit PCR_Receiver_Constants.py.

---

## Tips for Navigating the Code

- The process_pcr function is large but divided by **section headers** and **comments** for each major validation step.
- Most helpers are defined near where they are used.
- Search for SECTION: or `# ===` in process_pcr for quick navigation.
- Errors and warnings are counted and written to a per-PCR log file for detailed review.
- All file and API access is wrapped in helper functions for clarity.

---

## Example: Adding a New Validation

Suppose you want to add a check for a new required SQL statement:

1. Open PCR_Receiver.py.
2. Search for  
     ```
    # === SECTION: Pre-Validation Checks in process_pcr.
    ```

 ```

    # PCR_GUI.py
    class PCR_GUI:
        def on_submit(self): ...
        def validate_pcrs(self, user_input, use_test_env, allowed_schema): ...

    # PCR_Sender.py
    def run(user_input, use_test_env, allowed_schema="STG_CONV"): ...
    def build_pcr_list(input_arg, test_env): ...
    def validate(receiver_input, test_env_bool, allowed_schema): ...

    # PCR_Receiver.py
    def process_pcr(file_or_ritm, test_env_bool, allowed_schema="EMPTY"): ...
 ```

## Troubleshooting
If validation fails with a cryptic error, check the detailed output log for the PCR.
If the GUI freezes, make sure validation is running in a background thread.
If a new type of SQL statement is not recognized, add a pattern for it in process_pcr.
Contact
For questions about the code structure, contact the current maintainer or check the section headers and comments in the code for guidance.

## Version History ##
- **0.8** - Implemented the ServiceNow field checks
- **0.7** - Added the API to get ServiceNow fields, minor updates and bug fixes.
- **0.6** - Demo'd PCR Tool and rolled it out to Data Quality team. Aimed to tighten up Errors and Warnings for DA and DQ reading.
- **0.5** - Confirmed checking STG_CONV tables for accurate inputs IF the selected columns are included. Mandatory columns (such as UPDATED_BY for Update statements) increment an error for the reviewer if they are not included in the statement.
- **0.4** - Overhauled the PCR Automation Tool's GUI look and function. Updated the instructions, output screen, and added a new checkbox to use ServiceNow's test environment.
- **0.3** - Migrated the PCR_Receiver to use the sqlglot library instead of purely using the sqlparse library. This improves accuracy of validating PCRs greatly and allows for a structured way to detect and parse through SQL statements. Improved validation accuracy of INSERT and INSERT ALL statements, added multiple new checks for in-line comments and slashes after END; keyword. Code cleanups, docstrings, and multiple comments were also added.
    - 0.3.1 - Fixed full integration of sqlglot with pyinstaller. Added hotfix to date checking and to PCR_Connector_ServiceNow due to changed ServiceNow API URLs.
    - 0.3.2 - Integrated the usage of the truststore library to use the OS's certificate store instead of having to manually obtain the SSL certificate from ServiceNow.
- **0.2.1** - Fixes integration with ServiceNow's test environment API. Users now are required to obtain an SSL certificate in the form of a .pem or .crt file first before proceeding to use the Test Environment API. Tool no longer closes upon use and will reopen to allow users to use the tool again in quick succession. Cleaned up more code and added more documentation.
- **0.2** - Adding integration with ServiceNow's Test Environment API. Bug fixes on checking for the PCR number in a script and the APP_CTX procedure. Added code docstrings, documentation, and creation of this README file.
- **0.1.1** - Updated JRL_Tables.txt file to include the latest jorunal tables from MCP Release 12.4
- **0.1** - Initial release of automation tool. Works with both ServiceNow's API and also through manual input of files.