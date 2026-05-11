import PCR_Receiver
import os
import PCR_Connector_ServiceNow

USERNAME = os.getlogin()
CWD = os.getcwd()


def validate(receiver_input: str, test_env_bool: bool, allowed_schema: str) -> str:
    """Validates the passed in PCR and outputs its corresponding results.

    Args:
        receiver_input (str): The PCR's RITM number or a path to a .sql file that
            contains the PCR's script.
        test_env_bool (bool): Used to determine whether or not the ServiceNow test environment should be used.
            True means to use the test environment, False means to use production.

    Returns:
        The results of processing the script in the format:
            "receiver_input - Response" (Response is either FAIL, REVIEW, or PASS)
            "Errors {# of errors}       Warnings: {# of warnings}"
    """
    response, errors, warnings = PCR_Receiver.process_pcr(
        receiver_input, test_env_bool, allowed_schema)
    message = f"{receiver_input} - {response}\n"
    if errors or warnings:
        message += f"\tErrors: {errors}\t\tWarnings: {warnings}\n\n"
    return message


def build_pcr_list(input_arg: str, test_env: bool) -> list[str]:
    """Builds the list of PCRs to be validated.

    Args:
        input_arg (str): The user given input put into the GUI.
        test_env (bool): Used to determine whether or not the ServiceNow test environment should be used.

    Returns:
        A list of strings that can either be RITM numbers or filepaths.
    """
    if len(input_arg) == 0:
        cat_item, group = "PCR", "DA"
        return PCR_Connector_ServiceNow.get_pcr_list(cat_item, group, test_env)
    else:
        pcr_list = []
        if os.path.isdir(input_arg):
            for file_name in os.listdir(input_arg):
                file_path = os.path.join(input_arg, file_name)
                # Ensure it's a file (not a directory)
                if os.path.isfile(file_path) and file_name.endswith(".sql"):
                    pcr_list.append(file_path)
        else:
            # RITM number passed, check for validity in PCR_Receiver
            pcr_list.append(input_arg)
        return pcr_list


# def parse_input(input_arg: list[str]) -> tuple[bool, str]:
#     """Parses the input argument that is either passed in via command line or the GUI.

#     Args:
#         input_arg (list[str]): A list of strings which represent the user arguments passed
#         in by the user.

#     Returns:
#         tuple[bool, str]: Returns a boolean to determine whether or not the ServiceNow test
#         environment should be used and the arguments put in by the user.
#     """
#     test_env = input_arg and input_arg[0].upper() == "TEST"
#     argument = (
#         input_arg[1]
#         if test_env and len(input_arg) > 1
#         else input_arg[0] if input_arg else ""
#     )
#     return test_env, argument


def run(user_input: str, use_test_env: bool, allowed_schema: str = "STG_CONV") -> None:
    """The main function that runs the PCR validation. This should be called from the PCR_GUI module.

    Args:
        user_input (str): The input query that the user types into the GUI.
        use_test_env (bool): Boolean to determine whether or not to use ServiceNow's test environment,
            determined by the GUI.

    Returns:
        str: The resulting end result after all validation is complete is done.
    """
    if os.access(CWD, os.W_OK):
        end_results = f"Output folder: {CWD}\\\n\n"
    else:
        end_results = f"C:\\Users\\{USERNAME}\\Documents\\\n\n"

    if use_test_env:
        end_results += "----NOTICE: SET TO TEST ENVIRONMENT----\n\n"

    pcr_list = build_pcr_list(user_input, use_test_env)
    end_results += f"{len(pcr_list)} PCR(s) processed.\n"
    end_results += "Results:\n"

    for pcr in pcr_list:
        try:
            end_results += validate(pcr, use_test_env, allowed_schema)
        except Exception as e:
            end_results += f"{pcr} - FATAL RUNTIME ERROR\n"
            end_results += str(e) + "\n\n"
    return end_results
