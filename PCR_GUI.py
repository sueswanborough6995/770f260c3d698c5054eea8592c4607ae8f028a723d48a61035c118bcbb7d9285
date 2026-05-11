import tkinter as tk
from tkinter import messagebox, ttk
import threading
import PCR_Sender
import sys

VERSION = "0.8.0.3 Specific STG_CONV Message"
VERSION_TEXT = f"PCR_Validation\tVersion: {VERSION}"
MAIN_WINDOW_INITIAL_SIZE = (900, 325)
RESULT_WINDOW_INTIAL_SIZE = (750, 750)

PCR_VALIDATION_TEXT = f"""
Enter a RITM number, file name, or folder path. Leave the input box blank to process all PCRs from DA 
group.

To use the test environment, first check the checkbox down below. 
If you would like to process all PCRs in the test environment, leave the input box blank. 
Otherwise, please type in the RITM number of the PCR you want to process.
"""

# def message(type, title, message):
#     """Returns a message box based on the corresponding type argument.

#     Args:
#         type (str): Value used for the switch statement.
#         title (str): The title for the window.
#         message (str): The message to be shown within the window.

#     Returns:
#         A tkinter window depending on the passed in type argument.
#     """
#     match type:
#         case "info":
#             return messagebox.showinfo(title, message)
#         case "warn":
#             return messagebox.showwarning(title, message)
#         case "error":
#             return messagebox.showerror(title, message)
#         case "question":
#             return messagebox.askquestion(title, message)
#         case "okcancel":
#             return messagebox.askokcancel(title, message)
#         case "yesno":
#             return messagebox.askyesno(title, message)
#         case "yesnocancel":
#             return messagebox.askyesnocancel(title, message)
#         case "retrycancel":
#             return messagebox.askretrycancel(title, message)
#         case "input":
#             return simpledialog.askstring(title, message)


# root = tk.Tk()
# root.withdraw()


class PCR_GUI:
    def __init__(self) -> None:
        """
        Initializes the PCR Automation Tool's GUI.
        Builds the root, all windows, all frames, and all widgets.
        """
        self.root = tk.Tk()
        self.root.title(VERSION_TEXT)
        self._center_window(self.root, *MAIN_WINDOW_INITIAL_SIZE)

        # Set the theme of the GUI
        try:
            style = ttk.Style(self.root)
            style.theme_use("clam")
        except:
            pass

        # --- Main Screen UI ---
        self.main_frame = ttk.Frame(self.root)
        self.main_frame.pack(fill=tk.BOTH, expand=True)

        self.label = ttk.Label(
            self.main_frame, text=PCR_VALIDATION_TEXT, font=("", 14))
        self.label.pack()  # pady=(0, 5)

        # Checkbox for Test Env
        self.test_env_var = tk.BooleanVar()
        self.test_check_box = ttk.Checkbutton(
            self.main_frame, text="Use test environment.", variable=self.test_env_var
        )
        self.test_check_box.pack(pady=(0, 10))

        # Textbox for user input
        self.input_entry = ttk.Entry(self.main_frame, width=40)
        self.input_entry.pack(pady=(0, 20))
        self.input_entry.focus()  # Set focus on start

        self.button_frame = ttk.Frame(self.main_frame, width=40)
        self.button_frame.pack()

        # Optional textbox for username/schema input
        self.schema_label = ttk.Label(
            self.main_frame, text="Schema/Username (optional):")
        self.schema_label.pack()
        self.schema_entry = ttk.Entry(self.main_frame, width=40)
        self.schema_entry.pack(pady=(0, 5))

        # Submit button
        self.submit_btn = ttk.Button(
            self.button_frame, text="Submit", command=self.on_submit
        )
        self.submit_btn.pack(side=tk.LEFT, padx=5)

        self.status_label = ttk.Label(
            self.main_frame, text="", foreground="gray")
        self.status_label.pack(pady=(10, 0))

    def _center_window(self, window: tk.Wm, width: int, height: int) -> None:
        """Centers a window, given the window's width and height.

        Args:
            window (tk.Wm): The window to be centered.
            width (int): The width of the window.
            height (int): THe height of the window.
        """
        # Get screen width and height
        screen_width = window.winfo_screenwidth()
        screen_height = window.winfo_screenheight()

        # Calculate x and y coordinates for a centered window
        x = (screen_width / 2) - (width / 2)
        y = (screen_height / 2) - (height / 2)

        # Set the window's geometry
        window.geometry(f"{width}x{height}+{int(x)}+{int(y)}")

    def on_submit(self) -> None:
        """
        This function will run after the Submit button is pressed.
        The GUI will be updated to a loading/processing state and then will call
        the validate_pcrs() method in a separate thread to not fully freeze the GUI.
        """
        user_input = self.input_entry.get().strip()
        use_test_env = self.test_env_var.get()
        schema_input = self.schema_entry.get().strip().upper()

        # Update UI to loading state
        self.submit_btn.config(state=tk.DISABLED)
        self.input_entry.config(state=tk.DISABLED)
        self.test_check_box.config(state=tk.DISABLED)
        self.status_label.config(text="Processing...", foreground="blue")

        # Run the API call in a separate thread to prevent freezing the GUI
        threading.Thread(
            target=self.validate_pcrs, args=(
                user_input, use_test_env, schema_input), daemon=True
        ).start()

    def validate_pcrs(self, user_input: str, use_test_env: bool, allowed_schema: str) -> None:
        """
        Runs the ServiceNow and PCR validation functions from PCR_Sender. After running,
        the results are displayed to the show_results() method. If an error occurs and is not
        caught, then the show_error() method is called instead.

        Args:
            user_input (str): The input given by the user from the GUI's text box.
            use_test_env (bool): Used to determine whether or not to use the test envrionment.
        """
        try:
            # --- START OF SN API/PCR VALIDATION LOGIC ---
            validation_result = PCR_Sender.run(
                user_input, use_test_env, allowed_schema)
            # --- END OF API LOGIC ---
            # Schedule the result window update on the main UI thread
            self.root.after(0, self.show_results, validation_result)
        except Exception as e:
            self.root.after(0, self.show_error, str(e))

    def show_results(self, result: str) -> None:
        """
        Opens a new window to display the results after validation is ran.

        Args:
            result (str): The resulting message string created from
                validating all PCRs.
        """
        result_window = tk.Toplevel(self.root)
        result_window.title("Results")
        self._center_window(result_window, *RESULT_WINDOW_INTIAL_SIZE)
        result_window.grab_set()  # Modal: prevents interaction with main window until closed
        result_window.protocol(
            "WM_DELETE_WINDOW", lambda: self.close_window(result_window)
        )

        # Contents
        frame = ttk.Frame(result_window, padding="20")
        frame.pack(fill=tk.BOTH, expand=True)
        ttk.Label(frame, text="Validation Results:", font=("Arial", 12, "bold")).pack(
            anchor=tk.W
        )

        text_frame = ttk.Frame(frame)
        text_frame.pack(pady=10, fill=tk.BOTH, expand=True)
        scrollbar = ttk.Scrollbar(text_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        text_area = tk.Text(
            text_frame, wrap=tk.WORD, font=("Arial", 12), yscrollcommand=scrollbar.set
        )
        text_area.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        text_area.insert(tk.END, result)

        # OK Button to close and return
        ok_btn = ttk.Button(
            frame, text="OK", command=lambda: self.close_window(result_window)
        )
        ok_btn.pack(pady=5)

    def close_window(self, window: tk.Tk) -> None:
        """
        Closes the given window and resets the main screen.

        Args:
            window (tk.TK): The window to be closed.
        """
        window.destroy()
        self.reset_main_screen()

    def show_error(self, error_msg: str) -> None:
        """
        Handles and shows any errors that are uncaught in a new window.

        Args:
            error_msg (str): The error message to be displayed.
        """
        messagebox.showerror("Error", f"An error occurred:\n{error_msg}")
        self.reset_main_screen()

    def reset_main_screen(self) -> None:
        """
        Re-enable controls and clear inputs of the GUI's main screen.
        """
        self.submit_btn.config(state=tk.NORMAL)
        # self.cancel_btn.config(state=tk.DISABLED)
        self.input_entry.config(state=tk.NORMAL)
        self.test_check_box.config(state=tk.NORMAL)
        self.input_entry.delete(0, tk.END)
        self.status_label.config(text="Ready", foreground="green")
        self.input_entry.focus()
        # If we hid the root earlier: self.root.deiconify()


def main():
    app = PCR_GUI()
    if len(sys.argv) > 1:
        user_input = sys.argv[1]
        app.validate_pcrs(user_input)
    app.root.mainloop()


if __name__ == "__main__":
    main()
