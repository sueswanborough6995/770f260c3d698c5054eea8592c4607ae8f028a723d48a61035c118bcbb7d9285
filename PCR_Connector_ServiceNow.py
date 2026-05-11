import base64
import requests
import urllib.parse
import json

# IMPORTANT - This is to use the OS's certificate store
# instead of the on used by the requests library
import truststore
truststore.inject_into_ssl()

CAT_ITEM = {
    # Production Change Request (PCR)
    "PCR": "00a65c9edb566f009f07e5b74b96191e",
    "DBCR": "61eab1071bb7991461f33153cd4bcbf7",
}

ASSIGNMENT_GROUPS = {
    "DQ": "cd7ffe5a4f3cc6007af88b8d0210c74e",
    "DA": "284d153797226110e5f59634a253afa3",  # DAP - Data Administration
}

DA_QUERY_PARAMS = {
    "sysparm_display_value": "true",
    "sysparm_fields": "parent",
    "active": "true",
    "state": "1",
    "assignment_group": ASSIGNMENT_GROUPS["DA"],
    "cat_item": CAT_ITEM["PCR"],
    "short_description": "Review for Tech Approval",
    # This is the PCR State, which is a custom variable
    "variables.State": "Prepared"
}

DA_DBCR_QUERY_PARAMS = {
    "sysparm_display_value": "true",
    "sysparm_fields": "parent",
    "active": "true",
    "state": "1",
    "assignment_group": ASSIGNMENT_GROUPS["DA"],
    "cat_item": CAT_ITEM["PCR"],
    "short_description": "Review for Tech Approval",
    # This is the PCR State, which is a custom variable
    "variables.State": "Prepared"
}

API_USERNAME = "tbmd-api-pcrvalidation"
API_PASSWORD = "ir4-.jJrh?E?kUXFxf2oXxtp4B&ZhcFfts+5oB;^"

# Does not include the base attributes here
EXTRA_PCR_FIELDS = [
    'Application', 'Apply From', 'Apply To', 'Estimated Run Duration',
    'Financial Approval Details', 'Reapply Fix?', 'Release',
    'Request Title', 'Requested Run Time', 'Schema', 'Special Processing', 'Test Detail'
]


def get_auth() -> str:
    """Returns Base64 encoded authentication details.

    Returns:
        The Base64 encoded credentials used for the ServiceNow API.
    """
    credentials = f"{API_USERNAME}:{API_PASSWORD}"
    encoded_credentials = base64.b64encode(credentials.encode()).decode()
    return encoded_credentials


def extract_pcr_fields(attributes: list[dict], desired_names: list[str]) -> dict:
    """
    Filters and formats PCR attributes based on desired field names.

    Args:
        attributes (list[dict]): List of attribute dictionaries from get_pcr_attributes.
        desired_names (list[str]): List of field names to extract.

    Returns:
        dict: Mapping of field name to value, e.g. {'Application': 'mcp', ...}
    """
    result = {}
    for name in desired_names:
        # Find the attribute with the matching name
        attr = next(
            (item for item in attributes if item['name'] == name), None)
        result[name] = attr['value'] if attr else None
    return result


def get_pcr_from_api(ritm: str, test_env_bool: bool, desired_fields: list[str]) -> dict:
    """Gets a PCR's JSON data from ServiceNow.

    Args:
        ritm (str): The RITM number of the PCR.
        test_env_bool (bool): Used to determine whether or not the ServiceNow test environment should be used.
            True means to use the test environment, False means to use production.
        desired_fields (list[str], optional): List of names to extract and append

    Returns:
        dict: A dictionary which represents a JSON object from the ServiceNow
        API call. Desired fields appended.
    """
    auth_header = {"Authorization": f"Basic {get_auth()}"}
    env = "test" if test_env_bool else "prod"
    url = f"https://calpers{env}.servicenowservices.com/api/cpers/tbmd_api_pcrvalidation/{ritm}"

    response = requests.get(url, headers=auth_header)
    response_json = response.json()

    if not desired_fields:
        desired_fields = EXTRA_PCR_FIELDS

    if desired_fields:
        attributes = get_pcr_attributes(ritm, test_env_bool)
        filtered_fields = extract_pcr_fields(attributes, desired_fields)
        # Append to the 'result' dictionary
        if "result" in response_json:
            response_json["result"].update(filtered_fields)
        else:
            response_json.update(filtered_fields)

    return response_json


"""
    get_pcr_attirbutes returns a dictionary or a list of dictionaries containing the following:
     {'option_id': '', 'item_option_new_id': '', 'name': "", 'value': ''} i.e.:
     {'option_id': '13099162932f7e543984981d48373c05', 'item_option_new_id': '931f0a4b977fd114e5f59634a253af1a', 'name': 'Application', 'value': 'mcp'}
    
    Input variable:
    id can be two data types:
    - A RITM as a string, ex: 'RITM0372279'  -- This will extract ALL attributes associated to the RITM.
    - A list of item_option_ids.
    
    Tables queried:
    sc_item_option_mtom - Find which options are tied to the RITM
    item_option_new - Definitions/Name of option only
    sc_item_option - Option Values
"""


def get_pcr_attributes(id: str, test_env_bool: bool) -> list[dict]:
    auth_header = {"Authorization": f"Basic {get_auth()}"}
    env = "test" if test_env_bool else "prod"
    option_url = f"https://calpers{env}.servicenowservices.com/api/now/table/sc_item_option?sysparm_suppress_pagination_header=true&sysparm_query="
    option_def_url = f"https://calpers{env}.servicenowservices.com/api/now/table/item_option_new?sysparm_suppress_pagination_header=true&sysparm_query="
    option_url_append = ""
    temp_option_list = []
    option_list = []
    or_val = "^OR"
    isStr = isinstance(id, str)

    if isStr:
        url = f"https://calpers{env}.servicenowservices.com/api/now/table/sc_req_item?number={id}"
        ritm_response = requests.get(url, headers=auth_header)
        data = ritm_response.json().get("result", [])
        ritm_sys_id = data[0].get("sys_id")
        option_mtom_url = f"https://calpers{env}.servicenowservices.com/api/now/table/sc_item_option_mtom?sysparm_query=request_item.sys_id={ritm_sys_id}"
        mtom_response = requests.get(option_mtom_url, headers=auth_header)
        for options in mtom_response.json().get("result"):
            sc_item_options = options.get(
                "sc_item_option").get("value").split()
            for option_sys_id in sc_item_options:
                val = or_val if option_url_append else ""
                option_url_append += val + "sys_id=" + option_sys_id
    else:
        for option_sys_id in id:  # if list
            val = or_val if option_url_append else ""
            option_url_append += val + "sys_id=" + option_sys_id

    option_url += option_url_append
    option_response = requests.get(option_url, headers=auth_header)
    for option in option_response.json().get("result"):
        id = option.get("sys_id")
        def_id = option.get("item_option_new").get("value")
        # TRUNCATED HERE FOR POC, test details take a LOT of space... PLEASE REMOVE ONCE YOU SOLIDIFY CODE option.get("value")[:25]
        value = option.get("value")
        # value = option.get("value")[:25] if isStr else  value = option.get("value")
        temp_option_list.append(
            {"option_id": id, "item_option_new_id": def_id, "name": "", "value": value})

    # now query def id's to search for the names...
    option_def_url_append = ""
    for option_def_id in temp_option_list:
        val = or_val if option_def_url_append else ""
        option_def_id = option_def_id.get("item_option_new_id")
        option_def_url_append += val + "sys_id=" + option_def_id

    # extract and merge
    option_def_url += option_def_url_append
    option_def_response = requests.get(option_def_url, headers=auth_header)
    for option_def in option_def_response.json().get("result"):
        option_def_id = option_def.get("sys_id")
        option_def_title = option_def.get("question_text")
        for option in temp_option_list:
            if option.get("item_option_new_id") == option_def_id:
                option["name"] = option_def_title
                option_list.append(option)
                break
    # DEBUG
    sorted_data = sorted(option_list, key=lambda x: x['name'])
    # print(*sorted_data, sep='\n')

    return option_list


##################################
# Cat_Item: PCR, DBCR
# Group: DQ, DA
def get_pcr_list(cat_item: str, group_name: str, test_env_bool: bool) -> list["str"]:
    """
    Retrieves a list of PCRs based on the provided catalog item and group name.

    Args:
        cat_item (str): The catalog item name used to identify the corresponding catalog item ID.
        group_name (str): The name of the assignment group ('DA', 'DQ', etc.) used to determine the query logic.
        test_env_bool (bool): Used to determine whether or not the ServiceNow test environment should be used.
            True means to use the test environment, False means to use production.

    Returns:
        list[str]: A list of PCR numbers taken from the ServiceNow API.
    """
    # Can do +/- timedelta(days=7) or test out other timeframes
    # last_week_start = (datetime.datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d 00:00:00')
    # '^' = and  '^OR' = or
    # query = f"sys_created_on={last_week_start}^ORDERBYsys_created_on^active=true^cat_item={cat_item_id}"
    # Use one below when outside of testing.
    # query = f"assignment_group={group}^active=true^state!=^state!=6^cat_item={cat_item_id}{filter}^assigned_to={username}"
    auth_header = {"Authorization": f"Basic {get_auth()}"}
    process_list = []
    env = "test" if test_env_bool else "prod"
    base_url = f"https://calpers{env}.servicenowservices.com/api/now/table/sc_task"

    if group_name == "DA":
        pcr_table_url = f"{base_url}?{urllib.parse.urlencode(DA_QUERY_PARAMS, quote_via=urllib.parse.quote)}"
    else:
        pcr_table_url = None  # TODO IN THE FUTURE - SHOULD FAIL

    pcr_table_response = requests.get(pcr_table_url, headers=auth_header)

    for pcr in pcr_table_response.json().get("result"):
        process_list.append(pcr.get("parent").get("display_value"))

    return sorted(process_list)


# example ways to query get_pcr_attributes:
# get_pcr_attributes('RITM0372279', False)

# get_pcr_attributes('RITM0374170', False)
# get_pcr_attributes('RITM0372902', False)

# testList = ['13099162932f7e543984981d48373c05','17099162932f7e543984981d48373c04','9b099162932f7e543984981d48373c0a']  #Application, Apply From, Apply To
# get_pcr_attributes(testList, False)
