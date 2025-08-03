import sqlite3
import hashlib
import base64
from cryptography.fernet import Fernet
import tkinter as tk
from tkinter import simpledialog, messagebox, ttk


DB_NAME = "pass.db"


# Takes string and derives a key from it, this is then used to encrypt and decrypt the data. (if you encrypt data with a password, you can only decrypt it with the same password)
def make_key(master_pass):
    h = hashlib.sha256(master_pass.encode()).digest()
    return base64.urlsafe_b64encode(h)


def encrypt_data(fernet, text):
    return fernet.encrypt(text.encode()).decode() if text else ""


def decrypt_data(fernet, token):
    return fernet.decrypt(token.encode()).decode() if token else ""


# Create database with entries table if it does not exist
def db_init():
    con = sqlite3.connect(DB_NAME)
    cur = con.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS entries(id INTEGER PRIMARY KEY AUTOINCREMENT, site TEXT NOT NULL, username TEXT NOT NULL, password TEXT NOT NULL, link TEXT, notes TEXT)")
    con.commit()
    con.close()


# Insert new entry in database
def new_entry(fernet, site, username, password, link, notes):
    con = sqlite3.connect(DB_NAME)
    cur = con.cursor()
    cur.execute("INSERT INTO entries (site, username, password, link, notes) VALUES(?, ?, ?, ?, ?)", (
        encrypt_data(fernet, site),
        encrypt_data(fernet, username),
        encrypt_data(fernet, password),
        encrypt_data(fernet, link),
        encrypt_data(fernet, notes)
    ))
    con.commit()
    con.close()


# Update entry in database
def update_entry(fernet, entry_id, site, username, password, link, notes):
    con = sqlite3.connect(DB_NAME)
    cur = con.cursor()
    cur.execute("UPDATE entries SET site=?, username=?, password=?, link=?, notes=? WHERE id=?", (
        encrypt_data(fernet, site),
        encrypt_data(fernet, username),
        encrypt_data(fernet, password),
        encrypt_data(fernet, link),
        encrypt_data(fernet, notes),
        entry_id
    ))
    con.commit()
    con.close()


# Delete entry in database
def delete_entry(entry_id):
    con = sqlite3.connect(DB_NAME)
    cur = con.cursor()
    cur.execute("DELETE FROM entries WHERE id=?", (entry_id,))
    con.commit()
    con.close()


# Retrieve data from database from table entries
def load_db(fernet):
    con = sqlite3.connect(DB_NAME)
    cur = con.cursor()
    cur.execute("SELECT * FROM entries")
    rows = cur.fetchall()
    con.close()
    decrypted_rows = []
    for r in rows:
        decrypted_rows.append([
            r[0],
            decrypt_data(fernet, r[1]),
            decrypt_data(fernet, r[2]),
            decrypt_data(fernet, r[3]),
            decrypt_data(fernet, r[4]),
            decrypt_data(fernet, r[5]),
        ])
    return decrypted_rows


# GUI
class PassManagerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("PassManager")
        self.fernet = None

        self.login_window()

    # Clear window
    def clear_window(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    # Login window
    def login_window(self):
        self.clear_window()
        tk.Label(self.root, text="Master Password:").pack()
        self.pass_input = tk.Entry(self.root, show="*")
        self.pass_input.pack()
        self.pass_input.bind('<Return>', lambda event: self.login())
        tk.Button(self.root, text="Login", command=self.login).pack()

    # Login function
    def login(self):
        password = self.pass_input.get()
        if not password:
            messagebox.showwarning("Warning", "Please enter a password")
            return
        try:
            key = make_key(password)
            self.fernet = Fernet(key)
            db_init()
            self.main_window()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    # Main window
    def main_window(self):
        self.clear_window()
        self.tree = ttk.Treeview(self.root, columns=("Site", "Username", "Password", "Link", "Notes"), show='headings')
        for col in ("Site", "Username", "Password", "Link", "Notes"):
            if col == "Password":
                self.tree.heading(col, text=col)  # no command
            else:
                self.tree.heading(col, text=col, command=lambda c=col: self.sort_by_column(c, False))

        self.tree.pack()

        self.tree.bind("<Double-1>", self.copy_cell)

        tk.Button(self.root, text="Add Entry", command=self.add_entry_window).pack()
        tk.Button(self.root, text="Edit Entry", command=self.edit_selected).pack()
        tk.Button(self.root, text="Delete Entry", command=self.delete_selected).pack()

        self.refresh_tree()

    # Refresh data in main window
    def refresh_tree(self):
        for i in self.tree.get_children():
            self.tree.delete(i)
        entries = load_db(self.fernet)
        for e in entries:
            self.tree.insert('', 'end', iid=e[0], values=(e[1], e[2], '*' * len(e[3]), e[4], e[5]))

    # Open new window for adding or editing entry
    def open_entry_form(self, title, save_callback, initial_values=None):
        form = tk.Toplevel(self.root)
        form.title(title)
        form.grab_set()

        labels = ["Site", "Username", "Password", "Confirm Password", "Link", "Notes"]
        entries = []

        for i, label in enumerate(labels):
            tk.Label(form, text=label).grid(row=i, column=0, sticky='e')
            entry = tk.Entry(form, width=40)
            if initial_values:
                if label == "Password" or label == "Confirm Password":
                    entry.insert(0, initial_values[2] if label == "Password" else initial_values[2])
                elif label == "Site":
                    entry.insert(0, initial_values[0])
                elif label == "Username":
                    entry.insert(0, initial_values[1])
                elif label == "Link":
                    entry.insert(0, initial_values[3])
                elif label == "Notes":
                    entry.insert(0, initial_values[4])
            if "Password" in label:
                entry.config(show="*")
            entry.grid(row=i, column=1, pady=2)
            entries.append(entry)

        # Action when clicking on save button
        def on_save():
            site = entries[0].get()
            username = entries[1].get()
            password = entries[2].get()
            confirm_password = entries[3].get()
            link = entries[4].get()
            notes = entries[5].get()

            if not site or not username or not password or not confirm_password:
                messagebox.showwarning("Missing Data", "Site, Username, and both password fields are required.")
                return

            if password != confirm_password:
                messagebox.showerror("Mismatch", "Passwords do not match.")
                return

            save_callback(site, username, password, link, notes)
            form.destroy()

        tk.Button(form, text="Save", command=on_save).grid(row=len(labels), columnspan=2, pady=10)

    # Action when adding new entry
    def add_entry_window(self):
        def save(site, username, password, link, notes):
            new_entry(self.fernet, site, username, password, link, notes)
            self.refresh_tree()

        self.open_entry_form("Add Entry", save)

    # Action when editing entry
    def edit_selected(self):
        selected = self.tree.selection()
        if not selected:
            return
        entry_id = int(selected[0])
        entries = load_db(self.fernet)
        for e in entries:
            if e[0] == entry_id:
                def save(site, username, password, link, notes):
                    update_entry(self.fernet, entry_id, site, username, password, link, notes)
                    self.refresh_tree()

                initial_values = [e[1], e[2], e[3], e[4], e[5]]
                self.open_entry_form("Edit Entry", save, initial_values)
                break

    # Delete entry
    def delete_selected(self):
        selected = self.tree.selection()
        if selected:
            entry_id = int(selected[0])
            confirm = messagebox.askyesno("Confirm Delete", "Are you sure you want to delete this entry?")
            if confirm:
                delete_entry(entry_id)
                self.refresh_tree()

    # Copy to clipboard when double-clicking
    def copy_cell(self, event):
        selected = self.tree.selection()
        if not selected:
            return

        region = self.tree.identify("region", event.x, event.y)
        if region != "cell":
            return

        row_id = selected[0]
        col = self.tree.identify_column(event.x)  # e.g. "#1", "#2", etc.
        col_index = int(col[1:]) - 1  # convert "#1" → 0

        item = self.tree.item(row_id)
        cell_value = item['values'][col_index]

        if isinstance(cell_value, str):
            self.root.clipboard_clear()
            self.root.clipboard_append(cell_value)
            messagebox.showinfo("Copied", f"Copied: {cell_value}")

    # sort by column function
    def sort_by_column(self, col, descending):
        # Do nothing if the column is Password
        if col == "Password":
            return

        items = self.tree.get_children('')
        data = []

        for item in items:
            value = self.tree.set(item, col)
            data.append((value, item))

        data.sort(reverse=descending)

        for index, (val, item) in enumerate(data):
            self.tree.move(item, '', index)

        self.tree.heading(col, command=lambda: self.sort_by_column(col, not descending))


if __name__ == "__main__":
    root = tk.Tk()
    app = PassManagerApp(root)
    root.mainloop()