import tkinter as tk
import task1, task2, task3, task4, task5, task6, task7


window = tk.Tk()
window.title("DSP Tasks")
window.geometry("800x600")

#menu bar 
menu = tk.Frame(window)
menu.pack(side="left", fill="y")


#the task gui appears here
content = tk.Frame(window)
content.pack(side="right", fill="both", expand=True)

#tasks files
tasks = [
    task1, task2, task3, task4, task5, task6, task7
]

#page for each task
pages = {}

for number, task in enumerate(tasks, start=1):
    pages[number] = task.create_page(content)


def show_task(number):
    for page in pages.values():
        page.pack_forget()

    pages[number].pack(fill="both", expand=True)
    window.config(menu=getattr(pages[number], "menu_bar", ""))


# Create one button for each available task.
for number in range(1, len(tasks) + 1):
    button = tk.Button(
        menu,
        text=f"Task {number}",
        command=lambda n=number: show_task(n)
    )
    button.pack(padx=10, pady=8, fill="x")

show_task(1)

window.mainloop()