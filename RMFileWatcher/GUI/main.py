import customtkinter as ctk

app = ctk.CTk()
app.geometry("300x300")

# 宽度默认根据内容来定
btn = ctk.CTkButton(app, text="A Button")
btn.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")
app.grid_columnconfigure(0, weight=1)

checkbox_1 = ctk.CTkCheckBox(app, text="checkbox 1")
checkbox_1.grid(row=1, column=0, padx=20, pady=(0, 20), sticky="w")
checkbox_2 = ctk.CTkCheckBox(app, text="checkbox 2")
checkbox_2.grid(row=2, column=0, padx=20, pady=(0, 20), sticky="w")

app.mainloop()
