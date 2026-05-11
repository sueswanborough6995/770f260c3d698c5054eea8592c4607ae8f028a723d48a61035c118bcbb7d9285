# Data Quality Team - PCR Automation Tool Guide

> **Note:**  
> If you arrived here from the [SharePoint PCR Automation Tool Website](https://bitbucket.org/calpers/pcr-automation-tool/src/main/), you are now on Bitbucket.  
> You can always return to [this Bitbucket repository](https://bitbucket.org/calpers/pcr-automation-tool/src/main/) for the latest releases and documentation.

---

## Getting the Latest Version

1. **Switch to the main branch** from the branches tab (if not already there).

    ![Switching to 'main' branch](images/image.png)

2. **Navigate to the Release folder.**

3. **Find the latest release:**
    - Open the highest-numbered folder (e.g., 0.6).
    - Inside, open the highest subfolder (e.g., 0.6.3, then 0.6.3.5, etc.).
    - **Do not** click the first .exe you see unless you are sure it's the latest—**always go to the deepest/latest subfolder**.

      ![Selecting the largest value for the latest release](images/image-1.png)
      ![Selecting deepest/latest subfolder by clicking the highest values](images/image-2.png)

    - Sometimes you will have to tell Google or the browser to keep the .exe tool because it is detected as a malicious "unknown" entity. Just click keep and follow these instructions, ignoring the warning messages.

      ![Select "Download file"](images/image-10.png)

    - Click on the three dots

      !["Uncommon Download" message, ignore that](images/image-11.png)

      ![Select Keep](images/image-12.png) 

      !["Make sure you trust .exe message. Click "Keep Anyway""](images/image-13.png)


4. **Download the following files:**
    - The .exe file (the tool itself, from the latest subfolder).
    - The JRL_Tables.txt file (found in the main release folder, e.g., 0.6, _not_ in a subfolder).
        - You can also find JRL_Tables.txt floating in the main branch if needed.

        ![JRL_Tables.txt on the first page of the main branch](images/image-3.png)

    - To download JRL_Tables.txt from the main branch:
        - Click on the three dots to the right of the file and select **Open RAW**.

          ![Open the 3 dots on the text file and Open RAW to get to a page with the JRL_Tables](images/image-9.png)
        
        - Press **CTRL + S** to save, and save to the **same folder as the PCR Automation Tool**.
        - **Example:** If PCR Automation Tool is `C:\Users\jmorris\PCRAUTOMATION\PCR Validation.exe`, then save JRL_Tables.txt to `C:\Users\jmorris\PCRAUTOMATION`.

> **Tip:**  
> Place both the .exe and JRL_Tables.txt in the same folder.  
> This ensures the tool can find the .txt file using a relative path.  
> If not found, the tool will fail to run.

---

## Running the Tool

1. **Double-click the .exe file** to launch the tool.
    - If you see a warning, similar to a blue "Untrusted Author" warning, click the dropdown and choose **"Run Anyway"**. This warning will not appear after the first run.
    
    ![Blue Warning box for first run](images/image-4.png)

2. The tool window will appear—a medium-sized gray box with:
    - A **Test Environment** checkbox
    - A **RITMXXXXX** textbox (for the PCR number)
    - A **Schema** textbox that will be useful for **Data Quality**

![PCR Automation Tool small UI](images/image-5.png)
---

## How Data Quality Can Use the Tool

- **To validate a PCR you wrote:**
    - Paste the SQL script into the ServiceNow ticket and save it.
    - Enter the RITM number (e.g., RITM1234567) into the tool and click **Submit**.
    - The tool will pull the script from ServiceNow via API (recommended, as it checks Financial Impact flags and avoids manual file handling).
- **Alternative:**  
    - Save your SQL file in the same folder as the tool and enter the filename or folder name in the tool to validate locally.
    - If you enter a folder name, the tool will batch-validate all .sql files in that folder.

> **Schema Option:**  
> Data Quality typically uses their own schema/usernames (not STG_CONV).  
> Enter your schema (ex: canderso, CANDERSO, canDERSo) in the Schema textbox to enable STG_CONV-like checks for your tables (e.g., column requirements).  
> The tool will treat your schema as "allowed" and adjust its checks accordingly.

---

## Interpreting Results

- **Results Window:**  
  After submitting, a results window will show:
    - Each PCR you submitted (usually just one)
    - The result: **PASS**, **REVIEW**, or **FAIL**
    - The number of **Errors** and **Warnings**

    ![Validation Results Window showing the Error and Warning counts of each PCR ran](images/image-8.png)

- **Output Files:**  
  The tool creates a .txt output file for each PCR in the same folder where you ran the tool.

  ![PCR Tool, JRL_Tables.txt, and RITMXXXXX outputs all in the same folder, as they should be](images/image-6.png)

---

### What the Results Mean

- **PASS:**  
  No errors or warnings detected.  
  _You should still review the PCR manually—PASS means nothing obviously wrong was found, not that it's guaranteed correct._
- **REVIEW:**  
  Only warnings found.  
  _Always review these PCRs—warnings are common and may or may not be issues._
- **FAIL:**  
  Errors detected.  
  _These PCRs should be reviewed first, as errors often (but not always) mean the PCR will be rejected._

> **Note:**  
> The tool is designed to **err on the side of caution**.  
> This means you may see false positives, especially for warnings.

---

## Batch Review Feature

- If you **leave the textbox blank** and click **Submit**, the tool will automatically review **all PCRs in the Prepared state in ServiceNow** for Data Administration.
- If you run the tool multiple times, it will **overwrite output files** (not create duplicates).

![Empty RITMXXXX box and pressed Submit Button will run all Prepared PCRs from ServiceNow](images/image-7.png)

---

## Version Number

- The version number is always shown in the top left of the tool window.
- If you are concerned about using an outdated version, check this number.

---

## What the Tool Does **Not** Catch

Despite its thorough checks, the tool has several important limitations:

1. **No Database Querying:**  
   The tool does **not** connect to or query the database. It relies entirely on static analysis of SQL scripts.  
   - It cannot verify actual data, column existence, or relationships unless explicitly defined in the script (e.g., via `CREATE TABLE`).

2. **Complex/Templated PL/SQL Scripts:**  
   Scripts that build SQL dynamically (e.g., using `EXECUTE sql_statement` or string concatenation) are not analyzable by the tool.  
   - These may cause **Fatal Runtime Errors** or simply be skipped.  
   - If you see a "Fatal Runtime Error," review the PCR manually and notify the tool author.

3. **FROM Statement Data:**  
   The tool cannot detect or validate data inside FROM clauses.  
   - For example, a date literal inside a FROM clause will not be flagged, even if it should be.

4. **Asterisks (*) in Column Lists:**  
   If a statement uses * (e.g., `SELECT *`), the tool cannot resolve which columns are being referenced.  
   - This can lead to false positives or missed errors.

5. **Apply From and Apply To Dates:**  
   Due to ServiceNow security restrictions, the tool cannot check if "Apply From" and "Apply To" dates match or are valid for PCRs.  
   - This must be reviewed manually.

6. **Root Cause Analysis Field:**  
   The tool cannot verify the existence or content of the Root Cause Analysis field in ServiceNow.  
   - It cannot check if the field is filled out, or even if it is non-blank.

7. **History Insert String Content:**  
   While the tool checks that the History insert statement is syntactically correct, it does **not** validate the actual string being inserted.  
   - If the string is copied from another PCR, it may have the wrong PCR number, CIDs, or title.  
   - Review this field manually to ensure accuracy.

8. **Missing END Slashes:**  
   Warnings about missing END; slashes are common.  
   - These are often false positives, but should still be checked for correctness.

9. **Validation Results Output:**  
   When the script is run, the PCR has validation results and counts for checking to make sure the PCR did what it was supposed to do/change. The Tool does not validate these results whatsoever, these counts must be checked manually.

---

## Data Quality-Specific Tips

- **Schema Handling:**  
  If you use your username/schema instead of STG_CONV, enter it in the Schema textbox so the tool can apply the right checks.
  - The tool will treat your schema as "allowed" and adjust its checks for INSERT, UPDATE, CREATE, and DELETE statements.
  - If you use mandatory-to-statement-type columns, such as CREATED_BY or CREATE_DATE columns for Insert statements, in your schema tables, the values must still be correct (EX: -99XXXXXX or SYSDATE).

- **Financial Impact:**  
  If you run a .sql file that touches financial tables, the tool will always flag it as an error unless the Financial Impact flag is set in ServiceNow.  
  - Using the ServiceNow API (by entering the RITM number) is recommended for accurate validation.

- **Expect Warnings:**  
  Warnings are common and often blanket checks to draw attention to possible issues or best practices.  
  - For example, DELETE statements always generate a warning, but if the statement uses a STG_CONV table as a backup, the warning will be more specific ("typical-deletion pattern") to indicate less urgency.

- **Error vs. Warning:**  
  Errors _usually_ mean the PCR will be rejected, but context matters.  
  Warnings are more common and may require manual review to determine their significance.

- **Context Matters:**  
  The tool cannot always determine if, for example, a BEGIN_DATE value in an END_DATE column is valid—it will flag it, but you must review the context.

---

## Summary

- **PASS** does not automatically mean that DA will pass the PCR
- **Errors** usually mean a PCR will be rejected, but not always.
- **Warnings** are common and are meant to help you catch possible issues.
- The tool is designed to be conservative and may produce false positives.

---

## Questions or Issues?

- If you encounter unexpected results, fatal errors, or have suggestions, please contact the tool's maintainer or check the [Bitbucket repository](https://bitbucket.org/calpers/pcr-automation-tool/src/main/) for updates.

---

_Keep this guide handy and share with new team members!_
