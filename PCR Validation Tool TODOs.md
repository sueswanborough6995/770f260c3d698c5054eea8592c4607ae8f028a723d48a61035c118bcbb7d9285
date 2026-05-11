# PCR Validations TODO List

## TODOs:
- Bugfixes and accuracy checks
- Verify sequence generator matches table name?
	- Sometimes sequence generator does not have to match table, so we should give a warning instead of an error.
- Need to fully clean up date verification in INSERT, UPDATE, and MERGE statements.
- Need to parse through statements that do not have a statement type but should still be processed.
	- Mostly occurs within PL/SQL blocks and statements right after keywords such as BEGIN or FOR or IF.
	- Ex: BEGIN INSERT INTO TABLE(col1, col2, ...) VALUES (val1, val2, ...) will not be processed because the BEGIN blocks the statement from having a statement type.
- Detect PL/SQL Variables in special cases.
	- Current can do VAR_NAME VAR_TYPE := VAR_VALUE
	- Possible ways:
		- SELECT VAR_VALUE INTO VAR_NAME FROM DUAL;

-Check back to WIP version email thread. Look for test scenarios and RITMs. Clearing issues and negating False Positives are good based on the test environment.
-Testfiles: \\calpers-app2\fasb03\Data\DAS\DA\Projects\Automated PCR Validation\testfiles
-More testfiles: \\calpers-app2\fasb03\Data\DAS\DA\Projects\Automated PCR Validation\ServiceNow Test Environment Scripts
-Look at test environment Servicenow (need access)

-Going over the differences between PCRs, more errors with the new tool (but hopefully more specific) is good. Less Errors + Warnings than before is probably not good. DOING NOW

-If a Fatal Runtime Error occurs, acknowledge, display, and then continue checking--

-When do JRL_Tables get updated? After a release?

-DO Kerry mentioned having the tool discern between * and an extra value. Right now, it sees SELECT *, EFF_DATE and just sees 2 columns so that messes things up, often. Maybe there could be a complex way to add that check. However, for right now, throwing a false positive error is better than covering it up so I will leave it there for now. It's one of those things developers do to STG_CONV tables but not to the normal tables so the tool doesn't expect to catch them I guess.

-If DATE in a date column, give a warning

-NULL_DATE is okay in some END_DATE columns
-----------------------------
### Notes
Contact Jonathan Huggins for more information about the ServiceNow API.

https://calpersprod.service-now.com/api/cpers/tbmd_api_pcrvalidation/RITM0XXXXXX
- Example:
	- Requested Item Number (ie: RITM0123456)
	- URL to get the JSON file with all details will be https://calpersprod.service-now.com/api/cpers/tbmd_api_pcrvalidation/RITM0123456

API JSON Details:
- Requested Item Number,
- Item, (PCR, SCR etc)
- Financial Impact (boolean value)
- Test Detail
- SQL Script
- Tech Test Details
