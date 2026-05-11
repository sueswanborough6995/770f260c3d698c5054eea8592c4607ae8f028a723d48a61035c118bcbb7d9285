import re
import os
import os.path
import sqlparse
import PCR_Connector_ServiceNow
import PCR_Receiver_Constants as CONSTANTS
import sqlglot
from sqlglot import exp

USERNAME = os.getlogin()
CWD = os.getcwd()
# sqlglot recognizes SYSDATE as "CURRENT_TIMESTAMP()"
SYSDATE = "CURRENT_TIMESTAMP()"


def _load_jrl_file() -> list[str] | None:
    """Loads the journal tables text file, should be in the same directory and named "JRL_Tables.txt"

    Raises:
        FileNotFoundError: If the journal tables text file is not found in the same directory,
        raise this exception.

    Returns:
        List of journal table names if this function successfully opens and parses the journal tables text file.
        None if this function fails to open the journal tables text file.
    """
    jrl_file_path = "./JRL_Tables.txt"
    if os.path.isfile(jrl_file_path):
        with open(jrl_file_path, 'r') as JRL:
            return [jrl_table[4:] for jrl_table in JRL.read().splitlines()]
    else:
        raise FileNotFoundError(
            f"ERROR: JRL File {jrl_file_path} does not exist. Cannot do validation.\n")


def _load_pcr(file_or_ritm: str, test_env_bool: bool) -> tuple[str, str, bool, dict]:
    """Loads a PCR's SQL script either from a file or from ServiceNow's API.

    Args:
        file_or_ritm (str): This string is either the path to a .sql file or the RITM number
        test_env_bool (bool): Used to determine whether or not the ServiceNow test environment should be used.
           True means to use the test environment, False means to use production.

    Raises:
        FileNotFoundError: If a SQL file is given and the file could not be found, a FileNotFoundError will be raised.

    Returns:
        tuple[str, str, bool]: Returns a tuple consisting of the RITM number, the raw SQL script, and a boolean
         to indicate whether or not the PCR has financial impact.
    """
    if file_or_ritm.endswith('.sql'):
        if os.path.isfile(file_or_ritm):
            financial_impact = False

            ritm_match = CONSTANTS.PCR_RITM_PATTERN.search(file_or_ritm)
            if not ritm_match:
                raise FileNotFoundError(
                    f"ERROR: The file at {file_or_ritm} does not have a valid RITM number.")
            else:
                ritm_number = ritm_match.group()

            with open(file_or_ritm, 'r') as file:
                raw_sql_content = file.read()
        else:
            raise FileNotFoundError(
                f"ERROR: The file at {file_or_ritm} does not exist.")
        extra_fields_dict = {}
    else:
        ritm_number = file_or_ritm

        response_json = PCR_Connector_ServiceNow.get_pcr_from_api(
            file_or_ritm, test_env_bool, desired_fields=[])
        if not response_json or response_json.get("result").get("error"):
            raise FileNotFoundError(
                f"ERROR: Could not get {ritm_number} from ServiceNow's API.")

        result = response_json.get("result")

        raw_sql_content = response_json.get("result").get("sql_script")
        financial_impact = False if not response_json.get(
            "result").get("financial_impact") == "Yes" else True
        extra_fields_dict = {field: result.get(field) for field in result}
    return ritm_number, raw_sql_content, financial_impact, extra_fields_dict


def _determine_detailed_output_path(ritm_number: str) -> str:
    """Determines the path where the detailed output files will go.

    Args:
        ritm_number (str): The PCR's full RITM number.

    Returns:
        str: The path where the detailed output files will go.
    """
    if os.access(CWD, os.W_OK):
        output_file_path = CWD
    else:
        output_file_path = os.path.join(os.path.expanduser("~"), "Documents")
    return os.path.join(output_file_path, ritm_number + "_Detailed_Output.txt")


def _write_logfile_opening(ritm_number: str | int, logfile: 'Open file') -> None:
    """Writes a templated opening statement to the log file.

    Args:
        ritm_number (str | int): The RITM number found in ServiceNow.
        log_file (Open file): An open file that acts as the log file.
    """
    alternate_pcr_number = "-99" + ritm_number[-6:]
    logfile.write("This is the output file for PCR " +
                  str(ritm_number) + ". \n")
    logfile.write("The alternate PCR number is: " +
                  alternate_pcr_number + ".\n")
    logfile.write("====================================== THIS IS THE DETAIL SECTION WHERE WE CHECK FOR ERRORS =============================================")
    logfile.write("\n\n")


def _write_statement_to_log(statement: str, logfile: 'Open file') -> None:
    """Writes the passed in statement to the detailed output logfile.

    Args:
        statement (str): The SQL statement as a string.
        logfile (Open file): The detailed output logfile as an open file.
    """
    logfile.write(f"\tStatement: {statement}\n\n")


def _validate_table_name(table_name: str, statement_str: str, financial_impact: bool, logfile: 'Open file') -> bool:
    """Checks if the found table name is valid to pass in a PCR.

    Args:
        table_name (str): The name of the table in question.
        statement_str (str): The SQL statement that includes the table.
        financial_impact (bool): True if the PCR has Financial Impact marked, False otherwise.
        logfile (Open file): The detailed output logfile as an open file.

    Returns:
        bool: True if the table name is valid, False otherwise.
    """
    table_name = table_name.upper()
    if table_name in CONSTANTS.FINANCIAL_TABLES and not financial_impact:
        # Checking financial tables, error counts come later
        logfile.write(
            f"ERROR: Modifying financial table but Financial Impact has not been set to 'Yes'. (Table: {table_name}).\n")
        _write_statement_to_log(statement_str, logfile)
        return False
    elif any([
        table_name.startswith("REF_"),
        table_name.startswith("WF_"),
        table_name.startswith("LOV_")
    ]):
        logfile.write(
            f"WARNING: Inserting, deleting, or updating a REF, WF, or LOV table (Table: {table_name}).\n")
        _write_statement_to_log(statement_str, logfile)
        return False
    return True


def _check_for_column_list(sql_tree: sqlglot.Expression) -> bool:
    """Checks for an explicit column list in a SQL insert statement.

    Args:
        sql_tree (sqlglot.Expression): The abstract syntax tree of the SQL statement created by sqlglot.

    Returns:
        bool: True if the column list exists, false otherwise (need to raise warning and not process this insert)
    """

    return (sql_tree and sql_tree.this.expressions is not None)


def extract_update_statement_values(sql_tree: sqlglot.Expression) -> tuple[str, dict[str, str]]:
    """Extracts the table name and a column-value mapping of all columns being updated with their new values in
         an UPDATE statement.

    Args:
        sql_tree (sqlglot.Expression): The abstract syntax tree of the SQL statement created by sqlglot.

    Returns:
        tuple[str, dict[str, str]]: Returns a tuple consisting of the table name
         and a mapping of the updated columns to their new values.
    """
    if not sql_tree.this:
        raise ValueError("sql_tree.this is None; cannot extract table name.")
    table_name = sql_tree.this.name

    updates = sql_tree.expressions
    updates = {update.this.name: str(update.expression) for update in updates}

    return table_name, updates


def extract_merge_statement_values(sql_tree: sqlglot.Expression) -> tuple[str, dict[str, str]]:
    """Extracts the table name and a column-value mapping of all columns being updated with their new values in
         a MERGE statement.

    Args:
        sql_tree (sqlglot.Expression): The abstract syntax tree of the SQL statement created by sqlglot.

    Returns:
        tuple[str, dict[str, str]]: Returns a tuple consisting of the table name
         and a mapping of the updated columns to their new values.
    """
    if not sql_tree.this:
        raise ValueError("sql_tree.this is None; cannot extract table name.")
    table_name = sql_tree.this.name
    updates = sql_tree.args.get("whens").expressions[0].args.get("then")
    # EQUIVALENT: updates2 = ast.find(exp.When).find(exp.Update)
    updates = updates.expressions
    updates = {update.this.name: str(update.expression) for update in updates}

    return table_name, updates


def get_value_from_node(node: sqlglot.Expression) -> str:
    """Gets the name of the value out of a sqlglot value node as a str.

    Args:
        node (sqlglot.Expression): The node where the value will be extracted from.

    Returns:
        str: The name of the given node.
    """
#     if isinstance(node, exp.Alias):
#         return node.alias
#         # return str(node.this)
#     elif isinstance(node, exp.Column):
#         return str(node.this.args.get("table")) + "." + str(node.this.name) if node.this.args.get("table") else str(node.this.name)
#     elif isinstance(node, exp.Literal):
#         return str(node)
#     else:
#         raise TypeError(f"GOT NODE {repr(node)}")
    if isinstance(node, exp.Alias):
        node = node.this
        return get_value_from_node(node)
    elif isinstance(node, exp.Column):
        return str(node.this.args.get("table")) + "." + str(node.this.name) if node.this.args.get("table") else str(node.this.name)
    elif isinstance(node, exp.Subquery):
        # Assume all subqueries will be SELECT COL FROM TABLE, so extract the COL out
        return get_value_from_node(node.this.expressions[0])
    else:
        return str(node)
        # raise TypeError(f"Runtime error when trying to extract node name: {repr(node)}")

# FOR INSERT WITH SELECT


def extract_single_insert_with_select(sql_tree: sqlglot.Expression, table_schemas: dict = {}) -> tuple[str, dict[str, str]]:
    """Extracts the table name and a column-value mapping of all columns being inserted into with their insert values in
         an INSERT INTO statement using SELECT.

    Args:
         sql_tree (sqlglot.Expression): The abstract syntax tree of the SQL statement created by sqlglot.

    Returns:
         tuple[str, dict[str, str]]: Returns a tuple consisting of the table name
          and a mapping of the inserted columns to their new values.
    """
    table_node = getattr(sql_tree, "this", sql_tree.this)
    if not table_node:
        raise ValueError("Could not find table node in INSERT statement.")
    schema = getattr(table_node, "db", None)
    table_name = str(getattr(table_node, "this", table_node))
    full_table_name = f"{schema}.{table_name}" if schema else table_name

    select_node = getattr(table_node, "expression", sql_tree.expression)
    if not table_node:
        raise ValueError("Could not find Select node in INSERT statement.")

    # Try to get explicit column list first
    columns_inserting_into = []
    if hasattr(sql_tree.this, "expressions") and sql_tree.this.expressions:
        columns_inserting_into = [
            identifier.name for identifier in sql_tree.this.expressions]

    # If no explicit columns, infer from schema
    if not columns_inserting_into:
        """if full_table_name not in table_schemas:
            # Need to show the whole sql_tree to find out which attributes should be grabbed to get the schema and table_name
            raise ValueError(f"Table schema for {full_table_name} not found. Cannot infer columns.")"""
        if full_table_name in table_schemas:
            columns_inserting_into = [col for col,
                                      _ in table_schemas[full_table_name]]

    insert_mapping = {}
    value_nodes = sql_tree.expression.expressions
    insert_values = [get_value_from_node(value) for value in value_nodes]

    # for value in value_nodes:
    #      if isinstance(value, exp.Alias):
    #           insert_values.append(str(value.this))
    #      else:
    #           insert_values.append(str(value))
    #  select_nodes = sql_tree.expression.expressions
    #  insert_values = []
    #  for node in select_nodes:
    #       if not isinstance(node, exp.Alias):
    #            # if isinstance(node, sql_tree.CurrentTimestamp):
    #            #      insert_values.append("SYSDATE")
    #            # else:
    #            if node.args.get("table"):
    #                 insert_values.append(str(node.args.get("table").name) + "." + str(node.name))
    #            else:
    #                 insert_values.append(str(node))
    if columns_inserting_into:
        # Map as usual, but if more values than columns, add extra values with None as key
        for col, val in zip(columns_inserting_into, insert_values):
            if col not in insert_mapping:
                insert_mapping[col] = val
        if len(insert_values) > len(columns_inserting_into):
            for i, val in enumerate(insert_values[len(columns_inserting_into):]):
                insert_mapping[f"__EXTRA_VALUE_{i+1}"] = val
    else:
        # No columns, just store values with None or a placeholder key
        for i, val in enumerate(insert_values):
            insert_mapping[f"__VALUE_{i+1}"] = val

    return table_name, insert_mapping


def extract_single_insert_values(sql_tree: sqlglot.Expression, table_schemas: dict = {}) -> tuple[str, dict[str, str]]:
    """
    Extracts the table name and a column-value mapping of all columns being inserted into with their insert values in
    an INSERT INTO statement using VALUES.

    Args:
        sql_tree (sqlglot.Expression): The abstract syntax tree of the SQL statement created by sqlglot.

    Returns:
        tuple[str, dict[str, str]]: Returns a tuple consisting of the table name
        and a mapping of the inserted columns to their new values.
    """
    # Safely get table node
    table_node = getattr(sql_tree, "this", sql_tree.this)
    if not table_node:
        raise ValueError("Could not find table node in INSERT statement.")

    schema = getattr(table_node, "db", None)
    table_name = str(getattr(table_node, "this", table_node))
    full_table_name = f"{schema}.{table_name}" if schema else table_name

    # Try to get explicit column list first
    columns_inserting_into = []
    if hasattr(sql_tree.this, "expressions") and sql_tree.this.expressions:
        columns_inserting_into = [
            identifier.name for identifier in sql_tree.this.expressions]

    # If no explicit columns, infer from schema
    if not columns_inserting_into:
        # if full_table_name not in table_schemas:
        # Need to show the whole sql_tree to find out which attributes should be grabbed to get the schema and table_name
        # raise ValueError(f"Table schema for {full_table_name} not found. Cannot infer columns.")
        if full_table_name in table_schemas:
            columns_inserting_into = [col for col,
                                      _ in table_schemas[full_table_name]]

    # Safely get value nodes
    if not hasattr(sql_tree, "expression") or sql_tree.expression is None:
        raise ValueError("INSERT statement missing VALUES expression.")

    if not hasattr(sql_tree.expression, "expressions") or not sql_tree.expression.expressions:
        raise ValueError("VALUES clause missing expressions.")

    value_nodes = sql_tree.expression.expressions[0].expressions
    insert_values = [get_value_from_node(value) for value in value_nodes]

    # Build mapping
    insert_mapping = {}
    """for col, val in zip(columns_inserting_into, insert_values):
        insert_mapping[col] = val"""
    if columns_inserting_into:
        # Map as usual, but if more values than columns, add extra values with None as key
        for col, val in zip(columns_inserting_into, insert_values):
            insert_mapping[col] = val
        if len(insert_values) > len(columns_inserting_into):
            for i, val in enumerate(insert_values[len(columns_inserting_into):]):
                insert_mapping[f"__EXTRA_VALUE_{i+1}"] = val
    else:
        # No columns, just store values with None or a placeholder key
        for i, val in enumerate(insert_values):
            insert_mapping[f"__VALUE_{i+1}"] = val

    return table_name, insert_mapping


def extract_insert_all_values(sql_tree: sqlglot.Expression) -> tuple[list[str], list[dict[str, str]]]:
    """Extracts the table name and a list column-value mappings of all inserts inside of an
         INSERT ALL statement.

    Args:
         sql_tree (sqlglot.Expression): The abstract syntax tree of the SQL statement created by sqlglot.

    Raises:
         TypeError: Occurs if the expression type Insert or ConditionalInsert is not encountered. sqlglot should only have
          exp.Insert or exp.ConditionalInsert types for INSERT ALL statements, but this acts as a precaution in case those types
          are not present.

    Returns:
         tuple[list[str], list[dict[str, str]]]: Returns a tuple consisting of a list of all table names being inserted into
          and a list of all mappings of each insertion in the entire statement.
    """
    table_names = []
    insert_mappings = []
    all_inserts = sql_tree.expressions
    for insert in all_inserts:
        if isinstance(insert, exp.ConditionalInsert):
            insert = insert.this
        elif not isinstance(insert, exp.Insert):
            raise TypeError(
                f"Did not get type: exp.Insert or ConditionalInsert, got type {type(insert)} instead.")
        table_name, insert_mapping = extract_single_insert_values(insert)
        # TODO: need to handle case if no column list is provided for tables
        table_names.append(table_name)
        insert_mappings.append(insert_mapping)

    select_nodes = sql_tree.args.get("source").expressions
    select_mapping = {}
    for select in select_nodes:
        value = get_value_from_node(select)
        col_name = None
        if isinstance(select, exp.Alias):
            col_name = select.alias
        if col_name:
            select_mapping[col_name] = value
        else:
            select_mapping[value] = value

    for insert in insert_mappings:
        for col, val in select_mapping.items():
            if insert.get(col):
                insert[col] = val

    return table_names, insert_mappings


def extract_table_schema(sql_tree: sqlglot.Expression) -> tuple[str, str, list[tuple[str, str]]]:
    """
    Extracts schema name, table name, and ordered list of (column name, data type) from a CREATE TABLE statement.
    Returns: (schema, table_name, [(col_name, col_type), ...])
    """
    # Find the Table node
    table_node = sql_tree.find(sqlglot.exp.Table)
    schema = str(table_node.args.get("db")
                 ) if table_node.args.get("db") else None
    table_name = str(table_node.name)
    columns = []
    # Find the Schema node and its expressions (ColumnDef)
    schema_node = sql_tree.find(sqlglot.exp.Schema)
    if schema_node is not None:
        for coldef in schema_node.expressions:
            col_name = str(coldef.this.name)
            col_type = str(coldef.kind.this) if hasattr(
                coldef.kind, "this") else None
            columns.append((col_name, col_type))
    return schema, table_name, columns


def check_for_inline_comment(sql_line: str) -> bool:
    """Checks if the given line contains an inline comment or not.

    Args:
        sql_line (str): A given line from a SQL script.

    Returns:
        bool: True if the line contains an inline comment, False otherwise.
    """
    in_string = False
    string_char = None
    prev_char = None

    for j, char in enumerate(sql_line):
        if char in ("'", '"'):
            if not in_string:
                in_string = True
                string_char = char
            elif string_char == char and prev_char != "\\":
                in_string = False
                string_char = None
        elif char == "-" and not in_string:
            if j + 1 < len(sql_line) and sql_line[j+1] == "-":
                return True
        prev_char = char

    return False


def process_pcr(file_or_ritm: str, test_env_bool: bool, allowed_schema: str = "EMPTY") -> tuple[str, int, int]:
    """Processes the given PCR by its file name or RITM number.
    If by file name, then this function will open and read from the file. Otherwise, the PCR will be taken via ServiceNow's API.

    Args:
        file_name (str): The path to the file's name or RITM number in the format RITMXXXXXXX.
        test_env_bool (bool): Used to determine whether or not the ServiceNow test environment should be used.
           True means to use the test environment, False means to use production.

    Raises:
        FileNotFoundError: If the file_name argument could not be opened, then this exception is raised.

    Returns:
        tuple[str, int, int]: Returns the outcome message of validating the given PCR,
        the number of errors, and the number of warnings in that order.
    """
    # === SECTION: Input Loading and Setup ===
    jrl_tables = _load_jrl_file()
    file_or_ritm = file_or_ritm.strip()
    # Remove Fatal Runtime Quotes
    if file_or_ritm.startswith('"') and file_or_ritm.endswith('"'):
        file_or_ritm = file_or_ritm[1:-1]
    ritm_number, raw_sql_contents, financial_impact, extra_fields = _load_pcr(
        file_or_ritm, test_env_bool)
    raw_sql_contents = raw_sql_contents.upper()
    output_file = _determine_detailed_output_path(ritm_number)
    response = ""
    error_count = 0
    warning_count = 0
    if not allowed_schema:
        allowed_schema = "EMPTY"

    if not raw_sql_contents:
        error_count = 1
        response = f"ERROR: Could not get this PCR's SQL script."
        return response, error_count, warning_count

    # === SECTION: SQL Formatting and Parsing ===
    cleaned_sql = sqlparse.format(
        raw_sql_contents, keyword_case="upper", strip_comments=True)
    sql_statements = sqlparse.parse(cleaned_sql)

    alternate_pcr_number = "-99" + ritm_number[-6:]
    stg_conv_pattern = re.compile(r"STG_CONV\.PCR_" + ritm_number + ".*")
    username_stg_conv_pattern = re.compile(
        rf"{allowed_schema}\.PCR_" + ritm_number + ".*")
    pl_sql_variables = {}

    with open(output_file, "w") as logfile:
        _write_logfile_opening(ritm_number, logfile)

        # === SECTION: ServiceNow Ticket field checking. Might make into helper function for modularity
        if extra_fields:
            # Truncate all values to the first 25 characters
            """
            truncated_fields = {k: (v or '')[:25]
                                for k, v in extra_fields.items()}

            # Print each field individually: Debug, change later
            for name, value in truncated_fields.items():
                logfile.write(f"{name}: {value}\n")
            """

            # Application Specific Warnings
            application = extra_fields.get("Application")
            if application == "cec":
                cec_schema = extra_fields.get("Schema", None)
                cec_schema_str = cec_schema.upper() if cec_schema else "UNKNOWN"
                logfile.write(
                    f"WARNING: This is a CEC PCR. Make sure to select the proper schema ({cec_schema_str}) when reviewing the CEC PCR.\n")
                warning_count += 1

            # Estimated Run Duration
            estimated_run_duration = extra_fields.get("Estimated Run Duration")
            requested_run_time = extra_fields.get("Requested Run Time")
            if isinstance(estimated_run_duration, int) and estimated_run_duration >= 20 and requested_run_time.upper() not in ["AFTER 5 PM"]:
                logfile.write(
                    f"WARNING: Estimated Run Duration ({estimated_run_duration}) is greater than 20 minutes and the Requested Run Time is not set to After 5 PM. Notify DBAs to run after 5 PM.\n")
                warning_count += 1

            # Financial Approval Details
            fiscal_approval = extra_fields.get("Financial Approval Details")
            if financial_impact and fiscal_approval != "Fiscal approval attached.":
                logfile.write(
                    f"WARNING: Financial Impact is set to Yes but it does not look like Financial Approval is attached.\n")
                warning_count += 1

            # Notify Reviewer of a Release PCR
            release = extra_fields.get("Release")
            if release:
                logfile.write(
                    f"WARNING: Release number entered. Confirm this is a Release PCR and not an error.\n")
                warning_count += 1

            # Special Processing
            special_processing = extra_fields.get("Special Processing")
            if special_processing:
                logfile.write(
                    f"WARNING: Special Processing instructions detected: {special_processing}. Please notify DBAs before they apply the PCR.\n")
                warning_count += 1

            test_details = extra_fields.get("Test Detail")
            # What if test_details is null somehow? Will this raise a fatal error and stop execution?
            if test_details and ritm_number not in test_details:
                logfile.write(
                    f"ERROR: Test Details do not contain '{ritm_number}'. This may indicate incorrect PCR test results submission.\n")
                error_count += 1

        # === SECTION: Pre-Validation Checks ===
        inline_comments_line_nums = []
        for line_num, line in enumerate(raw_sql_contents.splitlines(), start=1):
            line = line.strip()
            if not line or line.startswith("--") or ("--" not in line):
                continue
            else:
                if check_for_inline_comment(line):
                    inline_comments_line_nums.append(line_num)

        if len(inline_comments_line_nums) > 1:
            warning_count += 1
            logfile.write(
                f"WARNING: In-line comments found at line(s) {inline_comments_line_nums}.\n\n")

        # Check for missing slashes after END;
        num_slashes_missing = 0
        for match in CONSTANTS.PL_SQL_END_PATTERN.finditer(cleaned_sql):
            next_word = match.group(2)
            if match.group(2) != r"/":
                if next_word.upper().startswith('END'):
                    # Another END statement, also valid
                    continue
                num_slashes_missing += 1
        if num_slashes_missing > 0:
            warning_count += 1
            logfile.write(
                f"WARNING: Found {num_slashes_missing} instance(s) of missing slashes (\"/\") after \"END;\" keyword.\n\n")

        # Check for SET_PSR_APP_CTX
        if not CONSTANTS.APP_CTX_PATTERN_BASE.search(cleaned_sql):
            logfile.write("ERROR: EXEC SET_PSR_APP_CTX not found!\n\n")
            error_count += 1
        else:
            app_ctx_match = CONSTANTS.APP_CTX_PATTERN_WITH_RITM.search(
                cleaned_sql)
            if not app_ctx_match:
                logfile.write(
                    f"ERROR: EXEC SET_PSR_APP_CTX is in an invalid format!\n\n")
                error_count += 1
            else:
                app_ctx_pcr_num = app_ctx_match.group("pcr_number")
                # In case get something like "- 99123456"
                app_ctx_pcr_num = "".join(app_ctx_pcr_num.split())
                if app_ctx_pcr_num != alternate_pcr_number:
                    logfile.write(
                        f"ERROR: EXEC SET_PSR_APP_CTX PCR number is incorrect! Should be -{alternate_pcr_number}.\n")
                    logfile.write(f"\tGot {app_ctx_match.group(0)}\n\n")
                    error_count += 1

        hlth_alternate_pcr_number = "99" + ritm_number[-6:]
        # Check for SET_PSR_APP_CTX
        if CONSTANTS.HLTH_SET_CMMN_PATTERN_BASE.search(cleaned_sql):
            # Does it match the proper amount of numbers?
            hlth_set_match = CONSTANTS.HLTH_SET_CMMN_PATTERN_WITH_RITM.search(
                cleaned_sql)
            # Or does it use a variable?
            hlth_set_var_match = CONSTANTS.HLTH_SET_VAR_PATTERN_WITH_RITM.search(
                cleaned_sql)
            # If neither then it is not in the proper format
            if not hlth_set_match and not hlth_set_var_match:
                logfile.write(
                    f"ERROR: HLTH_COMMON_PCR.SET_PCR_NUMBER is in an invalid format! Should be HLTH_COMMON_PCR.SET_PCR_NUMBER({hlth_alternate_pcr_number}) (no '-'). {hlth_set_var_match}\n")
                error_count += 1
            # If the pattern matched then we should expect numbers in the function
            elif hlth_set_match is not None:
                hlth_set_pcr_num = hlth_set_match.group("pcr_number")
                # In case get something like "- 99123456"
                hlth_set_pcr_num = "".join(hlth_set_pcr_num.split())
                if hlth_set_pcr_num != hlth_alternate_pcr_number:
                    logfile.write(
                        f"ERROR: HLTH_COMMON_PCR.SET_PCR_NUMBER number ('{hlth_set_pcr_num}') is incorrect! Should be {hlth_alternate_pcr_number} (no '-').\n")
                    error_count += 1

        # Check for PCR_INSERT_HISTORY
        pcr_history_match = CONSTANTS.PCR_HISTORY_PATTERN_WITH_RITM.findall(
            cleaned_sql)
        if not pcr_history_match:
            logfile.write(
                "ERROR: PCR_INSERT_HISTORY not found or is in an invalid format!\n\n")
            error_count += 1
        elif len(pcr_history_match) > 1:
            logfile.write(
                "ERROR: Multiple PCR_INSERT_HISTORY lines found!\n\n")
            error_count += 1
        else:
            matched_ritm_num = pcr_history_match[0][0]
            matched_description = pcr_history_match[0][1]
            if matched_ritm_num != ritm_number:
                logfile.write(
                    f"ERROR: INSERT_PCR_HISTORY PCR number is incorrect!\n")
                logfile.write(
                    f"\tGot {CONSTANTS.PCR_HISTORY_PATTERN_WITH_RITM.search(cleaned_sql).group(0)}\n\n")
                error_count += 1

            import string

            def remove_punctuation(text) -> str:
                return text.translate(str.maketrans('', '', string.punctuation))

            # split and normalize words
            EXCLUDED_WORDS = {'CID', 'and', 'is', 'a', 'of'}
            request_title = extra_fields.get("Request Title")
            description_words = set(
                word for word in remove_punctuation(matched_description).split() if word not in EXCLUDED_WORDS)
            title_words = set()
            if request_title:
                # title_words initialized above with Recurring check
                title_words = set(word.upper() for word in remove_punctuation(request_title).split(
                ) if word.upper() not in EXCLUDED_WORDS)

                # Find the intersection
                common_words = title_words & description_words

                if not common_words:
                    logfile.write(
                        "WARNING: No matching content was found between the history string and the ServiceNow request title. This may indicate an error in the history string.\n")
                    warning_count += 1

        # Apply To and Apply From with Reapply Fix
        apply_to, apply_from = extra_fields.get(
            "Apply To"), extra_fields.get("Apply From")
        reapply_fix = extra_fields.get("Reapply Fix?")
        """if not (apply_to and apply_from):
            logfile.write(
                "ERROR: One or both of the mandatory Apply To and Apply From fields are missing.\n")
            error_count += 1"""
        if apply_to != apply_from and reapply_fix in [None, "no"]:
            logfile.write(
                f"ERROR: Apply To and Apply From dates must be set to the same date if Reapply Fix is set to No.\n")
            error_count += 1
        elif apply_to != apply_from and reapply_fix not in [None, "no"]:
            if description_words and "RECURRING" not in description_words:
                logfile.write(
                    "ERROR: PCR History Insert string does not contain 'RECURRING' despite this being a RECURRING PCR.\n")
                error_count += 1
            if title_words and "RECURRING" not in title_words:
                logfile.write(
                    "ERROR: PCR Request Title in ServiceNow does not contain 'RECURRING' despite this being a RECURRING PCR.\n")
                error_count += 1

        # Check for commits
        commit_pattern_matches = re.findall(
            CONSTANTS.COMMIT_PATTERN, cleaned_sql, re.IGNORECASE)
        if commit_pattern_matches:
            logfile.write(
                f"ERROR: {len(commit_pattern_matches)} occurence(s) of the uncommented COMMIT keyword was or were found within the implementation details.\n\n")
            error_count += 1

        # Check required starting statements (once, before loop)
        first_four = [str(stmt).strip() for stmt in sql_statements[:4]]
        for name, pattern in CONSTANTS.REQUIRED_STARTING_STATEMENTS:
            if not any(pattern.search(stmt) for stmt in first_four):
                logfile.write(
                    f"ERROR: Missing {name} in the first four statements.\n")
                error_count += 1

        # Check for SERVEROUTPUT OFF (once, after loop)
        last_statement = str(sql_statements[-1]).strip()
        if not CONSTANTS.SERVEROUTPUT_PATTERN.search(last_statement):
            logfile.write(
                "ERROR: Did not get SET SERVEROUTPUT OFF at the very end of script!\n\n")
            error_count += 1

        # === SECTION: Statement Loop and Validation ===
        table_schemas = {}  # Used for cataloguing CREATE TABLE schemas
        for statement in sql_statements:
            # --- Parse and classify statement type ---
            raw_statement = str(statement).strip("\n")
            cleaned_statement = re.sub(
                r"\s+", " ", raw_statement, flags=re.DOTALL).strip()
            statement_type = statement.get_type()

            if statement_type == "UNKNOWN":
                # Try to match with known patterns
                for pattern in [
                    re.compile(r"INSERT\s+ALL.*;"),
                    re.compile(r"INSERT\s+INTO.*;"),
                    re.compile(r"UPDATE\s+.*;"),
                    re.compile(r"MERGE\s+.*;"),
                    re.compile(r"CREATE\s+TABLE\s*.*;"),
                    re.compile(r"DELETE\s+.*;"),
                    re.compile(r"ALTER\s+.*;")
                ]:
                    match = pattern.search(cleaned_statement)
                    if match:
                        statement_type = pattern.pattern[:pattern.pattern.index(
                            r"\s+")]
                        cleaned_statement = match.group(0)
                        break
            if statement_type != "UNKNOWN":
                try:
                    sql_tree = sqlglot.parse_one(
                        cleaned_statement, read=CONSTANTS.ORACLE)
                except (sqlglot.errors.ParseError, sqlglot.errors.TokenError):
                    sql_tree = None
                    statement_type = "UNKNOWN"
            else:
                sql_tree = None

            def validate_insert_or_update(col: str, val: str, correct_values: dict[str: str], logfile: 'Open file') -> tuple[int, int]:
                """Helper function to validate if each individual column-value mapping in an
                 insert or update statement is correctly implemented.

                Args:
                    col (str): The column being validated against.
                    val (str): The value being validated.
                    correct_values (dict[str, str]): This is a constant dictionary of hard coded mappings of columns to values
                     that are found in all INSERT or UPDATE statements.
                    logfile (Open file): The detailed output logfile as an open file.

                Returns:
                    tuple[int, int]: Returns a tuple of (error counts, warning counts) when validating the insert.
                """
                pl_sql_value = pl_sql_variables.get(val)
                if pl_sql_value:
                    val = pl_sql_value
                col_correct_val = correct_values.get(col)
                error_count, warning_count = 0, 0
                base_valid_dates = [
                    # "HIGH_DATE",
                    # "MIN_DATE",
                    # "NULL_DATE",
                    CONSTANTS.TO_DATE_PATTERN,
                    CONSTANTS.TRUNC_SYSDATE_SQLGLOT_PATTERN,
                    col  # The name of the column itself passed as a value is good
                ]
                # logfile.write(f"{col} : {val} ")

                # Initialize parsed components; assign only in matching branches
                year: int | None = None
                month: int | None = None
                day: int | None = None

                if re.search(CONSTANTS.TO_DATE_PATTERN, val):
                    if re.search(CONSTANTS.DAY_FIRST_PATTERN, val):
                        m = CONSTANTS.DAY_FIRST_PATTERN.search(val)
                        day = int(m.group('day'))
                        month = int(m.group('month'))
                        year = int(m.group('year'))
                        if not (1 <= day <= 31 and 1 <= month <= 12):
                            logfile.write(
                                f"ERROR: Got out-of-range day/month in TO_DATE value ({val}) for column {col}.\n")
                            error_count += 1
                    elif re.search(CONSTANTS.MONTH_FIRST_PATTERN, val):
                        m = CONSTANTS.MONTH_FIRST_PATTERN.search(val)
                        month = int(m.group('month'))
                        day = int(m.group('day'))
                        year = int(m.group('year'))
                        if not (1 <= day <= 31 and 1 <= month <= 12):
                            logfile.write(
                                f"ERROR: Got out-of-range month/day in TO_DATE value ({val}) for column {col}.\n")
                            error_count += 1
                    elif re.search(CONSTANTS.DAY_FIRST_ABBR_PATTERN, val):
                        m = CONSTANTS.DAY_FIRST_ABBR_PATTERN.search(val)
                        day = int(m.group('day'))
                        month = str(m.group('month'))
                        year = int(m.group('year'))
                        if not (1 <= day <= 31 and month in CONSTANTS.MONTH_ABBREVIATIONS):
                            logfile.write(
                                f"ERROR: Got out-of-range day/month in TO_DATE value ({val}) for column {col}.\n")
                            error_count += 1
                        if month in CONSTANTS.MONTH_ABBREVIATIONS:
                            month = CONSTANTS.MONTH_ABBREVIATIONS.index(
                                month) + 1
                    elif re.search(CONSTANTS.YEAR_FIRST_PATTERN, val):
                        m = CONSTANTS.YEAR_FIRST_PATTERN.search(val)
                        day = int(m.group('day'))
                        month = int(m.group('month'))
                        year = int(m.group('year'))
                        if not (1 <= day <= 31 and 1 <= month <= 12):
                            logfile.write(
                                f"ERROR: Got out-of-range month/day in TO_DATE value ({val}) for column {col}.\n")
                            error_count += 1
                    elif re.search(CONSTANTS.INCORRECT_DAY_FIRST_ABBR_PATTERN, val):
                        logfile.write(
                            f"WARNING: TO_DATE uses 'MM' for month, but the date value has a month abbreviation. Should be 'MON' in the format string instead. Value: ({val}) for column {col}.\n")
                        warning_count += 1
                    else:
                        logfile.write(
                            f"ERROR: TO_DATE pattern identified but not matching valid patterns: value ({val}) for column {col}.\n")
                        error_count += 1

                    # Detect and normalize sentinel dates for downstream usage.
                    if year is not None:
                        if year == 2600 and month == 12 and day == 1:
                            val = "NULL_DATE"
                        elif year == 1800 and month == 1 and day == 1:
                            val = "MIN_DATE"
                        elif year == 9999 and month == 12 and day == 31:
                            val = "HIGH_DATE"

                if col_correct_val:
                    pl_sql_value = pl_sql_variables.get(val)
                    if (pl_sql_value and pl_sql_value != col_correct_val) or \
                            (not pl_sql_value and col_correct_val != val):
                        col_correct_val = "SYSDATE" if col_correct_val == SYSDATE else col_correct_val
                        logfile.write(
                            f"ERROR: Got incorrect value ({val}) in this statement for {col} column, should be {col_correct_val}.\n")
                        if pl_sql_value:
                            logfile.write(
                                f"\tPL/SQL Variable {val}, Value: {pl_sql_value}.\n")
                        error_count += 1
                elif col.endswith("IND"):
                    if val not in [col, "'Y'", "'N'", "NULL"]:
                        if "IND" in val:
                            logfile.write(
                                f"WARNING: {col} set to '{val}' (contains 'IND'). Usually valid, but confirm it's correctness ('Y', 'N', NULL, or indicator name).\n"
                            )
                            warning_count += 1
                        else:
                            logfile.write(
                                f"ERROR: Column {col} is an indicator column and does not have a valid value (Value = {val}). Should be ('Y', 'N', NULL, or indicator name)\n"
                            )
                            error_count += 1
                # or col.endswith("_TIME")
                elif any(time_name in col for time_name in ["DTTM", "_TIME"]):
                    valid_time_values = [
                        SYSDATE, "SYSTIMESTAMP", "DTTM", "NULL_DATE"]
                    if not any([re.search(valid_time, val) for valid_time in valid_time_values]):
                        logfile.write(
                            f"ERROR: Got incorrect time for {col} (Value = {val}). Should be a time value such as SYSDATE.\n")
                        error_count += 1
                    if "TRUNC" in val:
                        logfile.write(
                            f"ERROR: 'Time' column {col} (assumes type DATE) should NOT use TRUNC(SYSDATE); use SYSDATE directly.\n")
                        error_count += 1
                elif any(date_name in col for date_name in ["BEGIN_DATE", "START_DATE"]):
                    valid_dates = base_valid_dates + [
                        "BEGIN_DATE",
                        "START_DATE",
                        "MIN_DATE"
                    ]
                    if "HIGH_DATE" in val:
                        logfile.write(
                            f"ERROR: HIGH_DATE should NOT be used for BEGIN_DATE column {col}.\n")
                        error_count += 1
                    elif not any([re.search(valid_date, val) for valid_date in valid_dates]):
                        logfile.write(
                            f"ERROR: Got incorrect date format (Value = {val if val != SYSDATE else "SYSDATE"}) for BEGIN/START DATE column {col}.\n")
                        error_count += 1
                # END_DATE strict check: testing needed
                elif any(date_name in col for date_name in ["END_DATE"]):
                    valid_dates = base_valid_dates + [
                        "END_DATE",
                        "HIGH_DATE"
                    ]
                    if "MIN_DATE" in val:
                        logfile.write(
                            f"ERROR: MIN_DATE should NOT be used for END_DATE column {col}.\n")
                        error_count += 1
                    elif "NULL_DATE" in val:
                        logfile.write(
                            f"WARNING: NULL_DATE should NOT be used for END_DATE column {col}. Should be 'HIGH_DATE'.\n")
                        warning_count += 1
                    elif any(date_name in val for date_name in ["BEGIN_DATE", "START_DATE"]) and val not in ["BEGIN_DATE", "START_DATE"]:
                        logfile.write(
                            f"WARNING: A 'BEGIN_DATE' value '{val}' is not automatically allowed in an END_DATE column '{col}', so make sure the context to use it is valid.\n")
                        warning_count += 1
                    elif not any([re.search(valid_date, val) for valid_date in valid_dates]):
                        logfile.write(
                            f"ERROR: Got incorrect date format (Value = {val if val != SYSDATE else "SYSDATE"}) for END_DATE column {col}.\n")
                        error_count += 1
                elif any(date_name in col for date_name in ["EFFECTIVE_DATE", "EFF_DATE"]):
                    valid_dates = base_valid_dates + [
                        "EFF_END_DATE",
                        "EFF_BEGIN_DATE",
                        "EFF_START_DATE",
                        "EFFECTIVE_DATE",
                        "EFF_DATE"
                    ]
                    if SYSDATE == val:
                        logfile.write(
                            f"ERROR: Got incorrect date for {col} (Value = {val if val != SYSDATE else "SYSDATE"}), should be TRUNC(SYSDATE).\n")
                        error_count += 1
                    elif not any([re.search(valid_date, val) for valid_date in valid_dates]):
                        logfile.write(
                            f"ERROR: Got incorrect date format (Value = {val if val != SYSDATE else "SYSDATE"}) for EFF DATE column {col}. \n")
                        error_count += 1
                # Hardcoded cases
                elif col == "BALANCE_DATE":
                    if val != "SYSTIMESTAMP":
                        logfile.write(
                            f"ERROR: Got incorrect date for {col} (Value = {val}), should be SYSTIMESTAMP.\n")
                        error_count += 1
                # Financial Request Identifier
                elif col == "REQUEST_IDENTIFIER":
                    if val != ritm_number[-6:]:
                        logfile.write(
                            f"ERROR: Got incorrect value ({val}) for Request Identifier column. Should be the last 6 digits of RITM '{ritm_number[-6:]}'")
                elif any(date_name in col for date_name in ["_DATE", "DATE"]):
                    # valid_dates = [
                    #      "HIGH_DATE",
                    #      "MIN_DATE",
                    #      "NULL_DATE",
                    #      "END_DATE",
                    #      # SYSDATE,
                    #      # "BEGIN_DATE",
                    #      # "EFF_END_DATE",
                    #      # "EFF_BEGIN_DATE",
                    #      # "EFFECTIVE_DATE",
                    #      CONSTANTS.TO_DATE_PATTERN,
                    #      CONSTANTS.TRUNC_SYSDATE_SQLGLOT_PATTERN,
                    #      # "NULL",
                    #      col # If the value of the date column is the column name itself
                    # ]
                    valid_dates = base_valid_dates + [
                        SYSDATE,
                        "NULL"
                    ]
                    if not any([re.search(valid_date, val) for valid_date in valid_dates]):
                        if val == "INTERFACE_EXTRACT_DATE":
                            logfile.write(
                                f"WARNING: '{val}' in a date column '{col}' is typically valid, but double-check that {val} is the correct (current) date and format (trunc(sysdate)).\n"
                            )
                        else:
                            logfile.write(
                                f"WARNING: Got potentially unverifiable date format (Value = {val if val != SYSDATE else "SYSDATE"}) for column {col}.\n")
                        # All conditions elicit a warning
                        warning_count += 1
                elif "USER_ID" in col:
                    valid_user_id_conditions = val in {
                        "794999", "NULL"} or "USER_ID" in val
                    if not valid_user_id_conditions:
                        logfile.write(
                            f"ERROR: Got incorrect SEC_USER_ID ({val}) in insert statement for {col} column.\n")
                        error_count += 1
                return error_count, warning_count

            # --- SECTION: Main validation logic for each statement type ---
            # Change later
            # logfile.write(f"{repr(sql_tree)}")
            # --- Validate INSERT statement ---
            if statement_type == "INSERT":
                CORRECT_INSERT_VALS = {
                    "CREATED_BY": alternate_pcr_number,
                    "CREATE_DATE": SYSDATE,
                    "UPDATED_BY": "NULL",
                    "UPDATE_DATE": "NULL_DATE",
                    "SEC_USER_ID": "794999"
                }

                REQUIRED_INSERT_COLUMNS = {
                    "CREATED_BY",
                    "CREATE_DATE"
                }

                orig_error_count, orig_warning_count = error_count, warning_count

                # --- Validate INSERT ALL statement, unique piece of INSERT statement types ---
                if cleaned_statement.startswith("INSERT ALL"):
                    tables, inserts = extract_insert_all_values(sql_tree)
                    for idx, insert_map in enumerate(inserts):
                        if not (tables[idx].startswith("STG_CONV.") or getattr(sql_tree.this, 'db', None) in [allowed_schema, "STG_CONV"]):
                            if not _validate_table_name(tables[idx], cleaned_statement, financial_impact, logfile):
                                if tables[idx] in CONSTANTS.FINANCIAL_TABLES and not financial_impact:
                                    error_count += 1
                                elif any([
                                    tables[idx].startswith("REF_"),
                                    tables[idx].startswith("WF_"),
                                    tables[idx].startswith("LOV_")
                                ]):
                                    warning_count += 1
                                    if tables[idx] == "WF_PROCESS":
                                        logfile.write(
                                            "WARNING: Related to above. Inserting ALL into WF_PROCESS, so make sure there is a matching record being INSERTED into WF_TASK and WF_TASK_HISTORY\n")
                                        warning_count += 1
                                    elif tables[idx] == "WF_TASK":
                                        logfile.write(
                                            "WARNING: Related to above. Inserting ALL into WF_TASK, so make sure there is a matching record being INSERTED into WF_TASK_HISTORY\n")
                                        warning_count += 1
                                else:
                                    # Just a blanket error count, _validate_table_name should have the proper message.
                                    logfile.write(
                                        "ERROR: _validate_table_name caught an error that isn't specified. Review code.")
                                    error_count += 1
                            for col, val in insert_map.items():
                                errors, warnings = validate_insert_or_update(
                                    col, val, CORRECT_INSERT_VALS, logfile)
                                error_count += errors
                                warning_count += warnings

                            # 1. Safely find the first Table node in the tree
                            table_node = sql_tree.find(exp.Table)

                            # 2. Safely extract the DB name (returns "" if missing, avoiding None errors)
                            db_name = table_node.text(
                                "db") if table_node else ""

                            # 3. Clean up logic: check table_name and the safely extracted db_name
                            is_invalid = not (
                                tables[idx].startswith("STG_CONV.") or
                                db_name in [allowed_schema, "STG_CONV"]
                            )

                            if is_invalid:
                                for correct_column in REQUIRED_INSERT_COLUMNS:
                                    if correct_column not in insert_map.keys():
                                        logfile.write(
                                            f"ERROR: Mandatory column '{correct_column}' not found in this insert ALL statement mapping.\n"
                                        )
                                        error_count += 1
                    # May need to be refactored in the future because there is a possibility that _validate_table_name and this line below print the statement twice
                    if error_count > orig_error_count or warning_count > orig_warning_count and logfile:
                        _write_statement_to_log(raw_statement, logfile)

                # --- Validate INSERT statements that aren't INSERT ALL, such as Insert with values and with select ---
                else:
                    # SELECT with list of columns
                    if isinstance(sql_tree.expression, exp.Select):
                        table_name, insert_map = extract_single_insert_with_select(
                            sql_tree, table_schemas)
                    # Most common type of PCR
                    elif isinstance(sql_tree.expression, exp.Values):
                        table_name, insert_map = extract_single_insert_values(
                            sql_tree, table_schemas)
                    else:
                        logfile.write(
                            f"ERROR: Got incorrect/unparsable syntax on this INSERT statement.\n")
                        _write_statement_to_log(raw_statement, logfile)
                        error_count += 1
                        continue

                    # Never actually gets executed, and if it doesn, that is a problem because we do check for lack of column list now and try to work around that?
                    if not _check_for_column_list(sql_tree):
                        warning_count += 1
                        logfile.write(
                            f"WARNING: This insert statement has no column list cannot be automatically validated.\n")
                        continue

                    orig_error_count = error_count

                    for col, val in insert_map.items():
                        errors, warnings = validate_insert_or_update(
                            col, val, CORRECT_INSERT_VALS, logfile)
                        error_count += errors
                        warning_count += warnings

                    # Causes double error with date column TO_DATE checking, might be possible to implement both in the future, but we care more about the other check for now
                    """def find_bad_dates_in_values(sql_tree, logfile=None, error_count=error_count) -> int:
                        #Scans all values in an INSERT ... VALUES clause for date literals not wrapped in TO_DATE/STR_TO_DATE.
                        #Returns True if any are found, else False.
                        date_patterns = [
                            # 01-01-2000
                            re.compile(r"\d{2}-\d{2}-\d{4}"),
                            # 01-JAN-2004 (case-insensitive)
                            re.compile(r"\d{2}-[A-Z]{3}-\d{4}", re.I)
                        ]

                        def is_str_to_date(expr):
                            # sqlglot parses TO_DATE as StrToDate
                            return expr.__class__.__name__ == "StrToDate"

                        # Get the VALUES clause
                        values_expr = getattr(
                            sql_tree.expression, "expressions", [])[0]
                        for value_expr in getattr(values_expr, "expressions", []):
                            # Skip TO_DATE/STR_TO_DATE
                            if is_str_to_date(value_expr):
                                continue
                            # Get the raw value as string
                            val_str = value_expr.sql() if hasattr(value_expr, "sql") else str(value_expr)
                            # Check against all patterns
                            for pattern in date_patterns:
                                if pattern.search(val_str):
                                    if logfile:
                                        logfile.write(
                                            f"ERROR: Found date literal '{val_str}' not wrapped in TO_DATE/STR_TO_DATE.\n")
                                        error_count += 1
                        return error_count"""

                    # 1. Safely find the first Table node in the tree
                    table_node = sql_tree.find(exp.Table)

                    # 2. Safely extract the DB name (returns "" if missing, avoiding None errors)
                    db_name = table_node.text("db") if table_node else ""

                    # 3. Clean up logic: check table_name and the safely extracted db_name
                    is_invalid = not (
                        table_name.startswith("STG_CONV.") or
                        db_name in [allowed_schema, "STG_CONV"]
                    )

                    # not (table_name.startswith("STG_CONV.") or getattr(sql_tree.this, 'db', None) in [allowed_schema, "STG_CONV"]):
                    if is_invalid:
                        for correct_column in REQUIRED_INSERT_COLUMNS:
                            if correct_column not in insert_map.keys():
                                logfile.write(
                                    f"ERROR: Mandatory column '{correct_column}' not found in this insert statement mapping.\n"
                                )
                                error_count += 1

                    if error_count > orig_error_count or warning_count > orig_warning_count and logfile:
                        _write_statement_to_log(cleaned_statement, logfile)

                    # -----This check does not alter error or warning counts inside of the function so we must do it after

                    # Need to add the other increments for the the other checks inside the function, but increment below, not in function
                    if not _validate_table_name(table_name, cleaned_statement, financial_impact, logfile):
                        if table_name in CONSTANTS.FINANCIAL_TABLES and not financial_impact:
                            # Increment here, right after _validate_table_nam because it doesn't increment in the function
                            error_count += 1
                        elif any([
                            table_name.startswith("REF_"),
                            table_name.startswith("WF_"),
                            table_name.startswith("LOV_")
                        ]):
                            # Warning_count incremented from the _validate_table_name check here
                            warning_count += 1

                            # -----WF PCRs are checked here based on the appropriate INSERT logic
                            if table_name == "WF_PROCESS":
                                logfile.write(
                                    "WARNING: Related to above. Inserting into WF_PROCESS, so make sure there is a matching record being INSERTED into WF_TASK and WF_TASK_HISTORY\n")
                                warning_count += 1
                                _write_statement_to_log(
                                    cleaned_statement, logfile)
                            elif table_name == "WF_TASK":
                                logfile.write(
                                    "WARNING: Related to above. Inserting into WF_TASK, so make sure there is a matching record being INSERTED into WF_TASK_HISTORY\n")
                                warning_count += 1
                                _write_statement_to_log(
                                    cleaned_statement, logfile)
                        else:
                            logfile.write(
                                "ERROR: _validate_table_name caught an error that isn't specified. Review code.")
                            error_count += 1
                            _write_logfile_opening(cleaned_statement, logfile)

            # --- Validate UPDATE statement ---
            elif statement_type == "UPDATE" or statement_type == "MERGE":
                table_name, update_mapping = extract_update_statement_values(
                    sql_tree) if statement_type == "UPDATE" else extract_merge_statement_values(sql_tree)

                # Check to skip STG_CONV tables, deactivated for now, STG_CONV is schema, not table name
                # or getattr(sql_tree.this, 'db', None) == "STG_CONV":
                """if table_name.startswith("STG_CONV.") or getattr(sql_tree.this, 'db', None) == "STG_CONV":
                    continue"""  # Can do whatever you want to STG_CONV tables

                if not _validate_table_name(table_name, cleaned_statement, financial_impact, logfile):
                    if any([
                        table_name.startswith("REF_"),
                        table_name.startswith("WF_"),
                        table_name.startswith("LOV_")
                    ]):
                        # Warning_count incremented from the _validate_table_name check here
                        warning_count += 1
                        if table_name == "WF_PROCESS":
                            # Check for typical columns being updated
                            typical_columns = {
                                "SYSTEM_MAP_TEXT",
                                "LOV_WF_PROCESS_STATUS_CD",
                                "PARTY_ID",
                                "OPT_LOCK_CTRL",
                                "UPDATED_BY",
                                "UPDATE_DATE"
                            }

                            # Check if ONLY typical columns are being updated
                            updated_columns = set(update_mapping.keys())
                            if updated_columns.issubset(typical_columns):
                                logfile.write(
                                    f"WARNING: Updating WF_PROCESS columns {', '.join(updated_columns)} is typically fine per business rules. Please review the WF documentation for any exceptions not caught.\n"
                                )
                                warning_count += 1
                                # Optionally, check for status change and recommend updating WF_TASK and inserting into WF_TASK_HISTORY
                            else:
                                # Updating columns outside the typical set
                                logfile.write(
                                    f"ERROR: Updating non-standard WF_PROCESS columns: {', '.join(updated_columns - typical_columns)}. See WF documentation.\n"
                                )
                                error_count += 1
                            # Independent check for status change
                            if "LOV_WF_PROCESS_STATUS_CD" in updated_columns:
                                logfile.write(
                                    "WARNING: Changing WF_PROCESS status (LOV_WF_PROCESS_STATUS_CD) may require updating WF_TASK and inserting a matching record into WF_TASK_HISTORY.\n"
                                )
                                warning_count += 1
                            if "OPT_LOCK_CTRL" not in updated_columns:
                                logfile.write(
                                    "WARNING: Best practice is to update OPT_LOCK_CTRL when updating WF_PROCESS.\n"
                                )
                                warning_count += 1
                            _write_statement_to_log(cleaned_statement, logfile)
                        elif table_name == "WF_TASK":
                            updated_columns = set(update_mapping.keys())
                            if "OPT_LOCK_CTRL" in updated_columns:
                                val = update_mapping.get("OPT_LOCK_CTRL", "")
                                # This is a simple pattern check to make sure that OPT_LOCK_CTRL is being incremented by 1
                                if not re.search(r"OPT_LOCK_CTRL\s*\+\s*1", val.replace(" ", "").upper()):
                                    logfile.write(
                                        "ERROR: OPT_LOCK_CTRL is present but may not be incremented by 1. Please verify business rule compliance with WF documentation.\n")
                                    error_count += 1
                            else:
                                logfile.write(
                                    "ERROR: OPT_LOCK_CTRL must be incremented by 1 on WF_TASK update per business rules WF documentation.\n")
                                error_count += 1
                            # (Optional) Check for WF_TASK_HISTORY insertion elsewhere in the script
                            logfile.write(
                                f"WARNING: Make sure there is a matching record being inserted into WF_TASK_HISTORY (OPT_LOCK_CTRL must match the to-be-inserted WF_TASK record).\n")
                            warning_count += 1
                            _write_statement_to_log(cleaned_statement, logfile)
                    elif table_name in CONSTANTS.FINANCIAL_TABLES and not financial_impact:
                        error_count += 1
                    else:
                        error_count += 1

                CORRECT_UPDATE_VALS = {
                    "UPDATED_BY": alternate_pcr_number,
                    "UPDATE_DATE": SYSDATE
                }

                REQUIRED_UPDATE_VALS = {
                    "UPDATED_BY": alternate_pcr_number,
                    "UPDATE_DATE": SYSDATE
                }

                orig_error_count, orig_warning_count = error_count, warning_count
                for col, val in update_mapping.items():
                    errors, warnings = validate_insert_or_update(
                        col, val, CORRECT_UPDATE_VALS, logfile)
                    error_count += errors
                    warning_count += warnings

                # 1. Safely find the first Table node in the tree
                table_node = sql_tree.find(exp.Table)

                # 2. Safely extract the DB name (returns "" if missing, avoiding None errors)
                db_name = table_node.text("db") if table_node else ""

                # 3. Clean up logic: check table_name and the safely extracted db_name
                is_invalid = not (
                    table_name.startswith("STG_CONV.") or
                    db_name in [allowed_schema, "STG_CONV"]
                )

                if is_invalid:
                    for correct_column in REQUIRED_UPDATE_VALS.keys():
                        if correct_column not in update_mapping.keys():
                            logfile.write(
                                f"ERROR: Mandatory column '{correct_column}' not found in this update statement mapping.\n"
                            )
                            error_count += 1

                if error_count > orig_error_count or warning_count > orig_warning_count:
                    _write_statement_to_log(raw_statement, logfile)

            # --- Validate UPDATE statement ---
            elif statement_type == "DELETE":
                table_name = sql_tree.find(exp.Table).name
                if table_name == "WARR_INSTR":
                    error_count += 1
                    logfile.write(
                        f"ERROR: Deleting from WARR_INSTR table! Refer to owner of Benefits Mgmt.\n")
                    _write_statement_to_log(raw_statement, logfile)
                    continue
                if not _validate_table_name(table_name, cleaned_statement, financial_impact, logfile):
                    if any([
                        table_name.startswith("REF_"),
                        table_name.startswith("WF_"),
                        table_name.startswith("LOV_")
                    ]):
                        # Warning added from _validate_table_name check
                        warning_count += 1
                        if table_name == "WF_PROCESS":
                            logfile.write(
                                f"ERROR: WF_PROCESS is not allowed to be deleted from. Must use batch process and TP_WF_CANCEL.")
                            error_count += 1
                        elif table_name == "WF_TASK":
                            logfile.write(
                                f"ERROR: WF_TASK is not allowed to be deleted from. Must use batch process and TP_WF_CANCEL.")
                            error_count += 1
                        elif table_name == "WF_CORRESP_TASK":
                            logfile.write(
                                f"WARNING: WF_CORRESP_TASK requires process and task to be completed before this record is deleted. Refer to WF document for query.")
                            warning_count += 1
                        _write_statement_to_log(cleaned_statement, logfile)
                    elif table_name in CONSTANTS.FINANCIAL_TABLES and not financial_impact:
                        error_count += 1
                    else:
                        error_count += 1

                # Skip if just deleting a STG_CONV table or similar
                # or getattr(sql_tree.this, 'db', None) == "STG_CONV":
                if (any(table_name.startswith(prefix) for prefix in ["STG_CONV", "TP", "TMP", "RP", allowed_schema]) or getattr(sql_tree.this, 'db', None) == "STG_CONV") and not financial_impact:
                    continue
                if table_name not in jrl_tables:
                    warning_count += 1

                    schema_name = None

                    # 1. Isolate the subquery (the "where" clause's inner query)
                    subquery = sql_tree.args.get("where")

                    if subquery:
                        # 2. Find the Table node within that subquery scope
                        # .find() returns the first instance found during a tree walk
                        table_node = subquery.find(exp.Table)

                        if table_node:
                            # 3. Safely get the database/schema name
                            # .db is a shortcut for table_node.args.get("db")
                            schema_name = getattr(table_node, "db", None)

                    if schema_name != None and schema_name in [allowed_schema, "STG_CONV"]:
                        logfile.write(
                            f"WARNING: Typical deletion pattern-{table_name} via {schema_name}. No backup table detected; please confirm backup exists in STG_CONV.\n")
                    elif table_name == "WARR_INSTR_TMPL_ITEM":
                        logfile.write(
                            f"WARNING: WARR_INSTR_TMPL_ITEM deleted records are preserved in WARR_DELINK_INFO.\n\n")
                    else:
                        logfile.write(
                            f"WARNING: {table_name} is being deleted from and has no journal table and might not have a backup table in STG_CONV.\n")
                    _write_statement_to_log(raw_statement, logfile)

            elif statement_type == "CREATE" or statement_type == "DROP" or statement_type == "ALTER":

                # === SECTION: ALTER Statement Handling ===
                if statement_type == "ALTER":
                    alter_session_match = CONSTANTS.ALTER_SESSION_PATTERN.search(
                        cleaned_statement)
                    # If you get a line such as ALTER SESSION SET CURRENT_SCHEMA = ...
                    if alter_session_match:
                        if alter_session_match.group("target_schema").strip() != "ENV98":
                            warning_count += 1
                            logfile.write(
                                f"WARNINIG: ALTER SESSION SET CURRENT_SCHEMA command is changing to a schema other than ENV98.\n")
                            _write_statement_to_log(raw_statement, logfile)
                    else:
                        # Not an ALTER SESSION, check if it's an ALTER TABLE
                        alter_table_match = CONSTANTS.SQL_DDL_PATTERNS.get(
                            "ALTER").search(cleaned_statement)
                        if alter_table_match:
                            table_name = str(sql_tree.this)
                            # Only allow ALTER on STG_CONV or allowed_schema tables
                            if not (table_name.startswith("STG_CONV.") or getattr(sql_tree.this, 'db', None) in [allowed_schema, "STG_CONV"]):
                                error_count += 1
                                logfile.write(
                                    f"ERROR: ALTER statement on a non-STG_CONV table found.\n")
                                _write_statement_to_log(raw_statement, logfile)
                        else:
                            # ALTER statement is not altering a table
                            warning_count += 1
                            logfile.write(
                                f"WARNING: Got an ALTER statement that is not altering a table.\n")
                            _write_statement_to_log(raw_statement, logfile)
                    continue

                # === SECTION: CREATE/DROP Statement Handling ===
                # Only run for CREATE or DROP, not ALTER
                if not isinstance(sql_tree, sqlglot.expressions.Command):
                    # Extract schema, table name, and columns from CREATE TABLE
                    schema, table_name, columns = extract_table_schema(
                        sql_tree)
                    full_table_name = f"{schema}.{table_name}" if schema else table_name
                    table_schemas[full_table_name] = columns

                    # Find table node for further checks
                    table_node = sql_tree.find(exp.Table)
                    table_name = table_node.name
                    schema = table_node.args.get("db")

                # Allows for Data Quality or other schemas to be recognized if inserted into UI Textbox
                patterns = [stg_conv_pattern, username_stg_conv_pattern]
                full_table_name = f"{str(schema)}.{str(table_name)}"

                fail_conditions = [
                    schema is not None and str(schema).upper() not in [
                        "STG_CONV", allowed_schema],
                    schema is None,
                    not any(p.search(full_table_name) for p in patterns)
                ]

                fail_condition_messages = [
                    "Schema is not 'STG_CONV'.",
                    "Schema is None.",
                    "Table name does not match the STG_CONV pattern."
                ]

                if any(fail_conditions):
                    error_count += 1
                    # Get the messages for the failed conditions
                    failed_messages = [msg for cond, msg in zip(
                        fail_conditions, fail_condition_messages) if cond]
                    logfile.write(
                        f"ERROR: A STG_CONV table is named incorrectly or a non-STG_CONV table is being created, altered, or dropped. (Table: {table_name}).\n")
                    logfile.write("Fail conditions:\n")
                    for msg in failed_messages:
                        logfile.write(f"  - {msg}\n")
                    logfile.write(
                        f"Should be: {"STG_CONV.PCR_" + ritm_number}_ABCXYZ\n")
                    _write_statement_to_log(raw_statement, logfile)
            else:
                for word in CONSTANTS.DISCARD_STATEMENT_STARTING_WORDS:
                    if cleaned_statement.startswith(word):
                        if word == "DECLARE":
                            pl_sql_variables.clear()

                        # Output errors for Financial marked as No — HEALTH PCRs that use the Financial Functions/touch Financial Tables
                        elif word == "HLTH_COMMON_PCR":
                            """warning_count += 1
                            logfile.write(
                                "WARNING: Got Health PCR, need to manually verify for now.\n")"""
                            if not financial_impact and any(
                                w in cleaned_statement for w in [
                                    "HLTH_COMMON_PCR.CREATE_LIABILITY_ADJUSTMENT",
                                    "HLTH_COMMON_PCR.CHG_LIAB_PMT_METHOD_TO_MAN_CHK"
                                ]
                            ):
                                error_count += 1
                                logfile.write(
                                    f"ERROR: Got Health PCR modifying Financial table and Financial Impact is not set to Yes.\n")
                                _write_statement_to_log(raw_statement, logfile)
                            continue
                        cleaned_statement = cleaned_statement[cleaned_statement.find(
                            word) + len(word) + 1:].strip()
                if ":=" in cleaned_statement:
                    pl_sql_var_match = CONSTANTS.PL_SQL_VARIABLES_PATTERN.search(
                        cleaned_statement)
                    if pl_sql_var_match:
                        var_name, var_value = pl_sql_var_match.group(
                            "var_name").strip(), pl_sql_var_match.group("var_value").strip()
                        pl_sql_variables[var_name] = var_value

        outcome = ""
        if error_count == 0 and warning_count == 0:
            outcome = "PASS"
        elif error_count == 0 and warning_count != 0:
            outcome = "REVIEW"
        else:
            outcome = "FAIL"
        logfile.write(f"================================\n")
        logfile.write(f"PCR Validation: {outcome}\n")
        logfile.write(f"================================\n")
        response = f"{outcome} {response}"

    return response, error_count, warning_count
