# PCR Automation Tool – What It Checks

## Overview

The PCR Automation Tool performs a series of automated checks on submitted PCRs (Production Change Requests).  
It flags issues as **Errors** or **Warnings** to help reviewers prioritize and understand potential problems.

---

## General Checks

- **ServiceNow Ticket Fields**
    - Application Warnings:
      - If Application is "cec", warns to select the proper schema when reviewing the PCR.

    - Run Duration:
      - Warns if estimated run duration is ≥ 20 minutes and requested run time is not "AFTER 5 PM".

    - Financial Approval:
      - Warns if financial impact is set but financial approval is not attached.

    - Release PCR:
      - Warns if a release number is entered to confirm it’s a Release PCR.

    - Special Processing:
      - Warns if special processing instructions are present to notify DBAs.

    - Test Details:
      - Errors if test details do not contain the RITM number.

- **Inline Comments:**  
  - Flags lines with inline comments (e.g., -- within SQL statements).
  - Multiple inline comments trigger a warning.

- **Missing END Slashes:**  
  - Checks for missing / after END; in PL/SQL blocks.
  - Missing slashes trigger warnings.

- **Required Statements:**  
  - Checks for presence of required starting statements (e.g., `SET SERVEROUTPUT OFF`, `SET_PSR_APP_CTX`, `SET DEFINE OFF`).
  - Checks for correctness of HLTH_COMMON.SET_PCR_NUMBER() if included.
  - Missing or malformed statements trigger errors.

- **Uncommented COMMIT Statements:**  
  - Flags any uncommented COMMIT found in the implementation details as an error.

---

## Statement-by-Statement Checks

### INSERT Statements

- **Mandatory Columns:**  
  - For non-STG_CONV tables, checks for presence of CREATED_BY and CREATE_DATE.
  - Missing columns trigger **errors**.

- **Column Value Validations:**  
  - Checks that values for columns like CREATED_BY, CREATE_DATE, UPDATED_BY, UPDATE_DATE, SEC_USER_ID are correct (e.g., -99XXXXXX, SYSDATE, NULL, 794999).
  - Incorrect values trigger **errors**.

- **Date Format Checks:**  
  - Ensures date literals are wrapped in TO_DATE() or similar.
  - Checks for valid date formats and values (e.g., day/month ranges, abbreviations).
  - Invalid or out-of-range dates trigger **errors** or **warnings**.

- **Indicator Columns:**  
  - Checks that columns ending in IND have valid values ('Y', 'N', NULL, or indicator name).
  - Invalid values trigger **errors** or **warnings**.

- **Time Columns:**  
  - Validates that time columns (DTTM, _TIME) use appropriate values (SYSDATE, SYSTIMESTAMP, etc.).
  - Use of TRUNC(SYSDATE) in time columns triggers an **error**.

- **Workflow Table Checks:**  
  - Special **warnings** for inserts into WF_PROCESS and WF_TASK to remind reviewers to check related tables.

- **Financial Table Checks:**  
  - Modifying financial tables without Financial Impact set to 'Yes' triggers an **error**.

### UPDATE & MERGE Statements

- **Mandatory Columns:**  
  - For non-STG_CONV tables, checks for presence of UPDATED_BY and UPDATE_DATE.
  - Missing columns trigger **errors**.

- **Column Value Validations:**  
  - Checks that values for columns like UPDATED_BY, UPDATE_DATE are correct.
  - Incorrect values trigger **errors**.

- **Workflow Table Checks:**  
  - **Warnings** and **errors** for updates to WF_PROCESS and WF_TASK:
    - Reminders to update related tables and fields (e.g., OPT_LOCK_CTRL must be incremented).
    - Errors for updating non-standard columns.

- **Financial Table Checks:**  
  - Modifying financial tables without Financial Impact set to 'Yes' triggers an **error**.

### DELETE Statements

- **Workflow Table Checks:**  
  - **Errors** for deleting from WF_PROCESS and WF_TASK (must use batch process).
  - **Warnings** for deleting from WF_CORRESP_TASK (reminder to check process/task completion).

- **Journal Table Checks:**  
  - **Warns** if deleting from a table without a journal table or backup in STG_CONV.
    - Specific *typical-deletion pattern* **warning** message is displayed if a common (typically fine) deletion pattern is detected

- **Financial Table Checks:**  
  - Deleting from financial tables without Financial Impact set to 'Yes' triggers an **error**.

### CREATE/DROP/ALTER Statements

- **Schema/Table Name Validation:**  
  - **Errors** if creating, altering, or dropping a table outside of STG_CONV or allowed schema.
  - Checks for correct naming patterns.

- **ALTER SESSION Checks:**  
  - **Warning** if `ALTER SESSION SET CURRENT_SCHEMA` is used to change schema to anything other than ENV98.

- **ALTER TABLE Checks:**  
  - **Errors** if altering a non-STG_CONV table.

---

## Special Business Rule Checks

- **Health PCRs:**  
  - **Errors** if Health PCRs modify financial tables without Financial Impact set to 'Yes'.

- **PL/SQL Variable Assignments:**  
  - Tracks variable assignments for later validation in statements.

---

## Error vs. Warning

- **Errors:**  
  - Typically indicate a PCR will be rejected.
  - Examples: Missing required columns, incorrect values, modifying financial tables without proper flags, invalid date formats.

- **Warnings:**  
  - Draw attention to possible issues or best practices.
  - Examples: Inline comments, missing slashes, workflow reminders, unverifiable date formats, deleting from tables without journal/backup.

---

## Summary Table

| Check Type                | Error | Warning | Description                                   |
|---------------------------|-------|---------|-----------------------------------------------|
| Inline comments           |       |   ✔     | Multiple inline comments in script            |
| Missing END slashes       |       |   ✔     | PL/SQL block missing / after END;         |
| Required statements       |   ✔   |         | Missing/malformed required statements         |
| COMMIT statements         |   ✔   |         | Un-commented COMMIT found                     |
| Mandatory columns         |   ✔   |         | Missing CREATED_BY, CREATE_DATE, etc.     |
| Column value validation   |   ✔   |         | Incorrect values for key columns              |
| Date format/values        |   ✔   |   ✔     | Invalid date formats, out-of-range values     |
| Indicator columns         |   ✔   |   ✔     | Invalid values for indicator columns          |
| Time columns              |   ✔   |         | Incorrect values or use of TRUNC(SYSDATE)     |
| Workflow table reminders  |       |   ✔     | Reminders to check related WF tables          |
| Financial table checks    |   ✔   |         | Modifying/deleting without Financial Impact   |
| Journal table checks      |       |   ✔     | Deleting from table without journal/backup    |
| Schema/table name checks  |   ✔   |         | Incorrect schema or table naming              |
| ALTER SESSION checks      |       |   ✔     | Changing schema to something other than ENV98 |
| Health PCRs               |   ✔   |         | Modifying financial tables w/o flag           |
| Service Now ticket fields (Apply To, Apply From, Reapply, History and Title, etc.) |  |    ✔  | The non-code ServiceNow fields have validation too |

---

## Notes

- The tool is designed to **err on the side of caution**—false positives are possible, especially for warnings.
- Always review flagged PCRs manually for context and correctness.

---

_Keep this guide handy for quick reference when reviewing PCR validation results!_
