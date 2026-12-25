import tkinter as tk
import serial

# On Windows, change to a COM port, e.g. COM3
SERIAL_PORT = "/dev/ttyACM0"
BAUD_RATE = 9600
SERIAL_TIMEOUT_S = 1
ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=SERIAL_TIMEOUT_S)
ser.reset_input_buffer()

RX_POLL_MS = 20
rx_buf = bytearray()

DGT_MSG_ACK = 0x01
DGT_MSG_HELLO = 0x02
DGT_MSG_TIME = 0x04
DGT_MSG_BUTTON = 0x05

# Frame byte positions
FRAME_LENGTH = 1
FRAME_TYPE = 2
ACK_CMD = 3
ACK_STATUS = 4

# The length byte also counts the I2C address byte, which is not forwarded
ADDRESS_BYTES = 1
MIN_FRAME_LEN = 2  # Source and length

# rm: Received Message
# Mapping for original DGTPi project
BTN_NEW = 3   # rm[4]: button state now
BTN_OLD = 4   # rm[5]: button state before
BTN_TIME = 7  # rm[8]: sent with the release

BTN_FRONT_MASK = 0x1F
BTN_ON_OFF = 0x20
BTN_LEVER = 0x40

# Front button bits
BTN_BACK = 0x01
BTN_MINUS = 0x02
BTN_PLAY_PAUSE = 0x04
BTN_PLUS = 0x08
BTN_FORWARD = 0x10

# Shifts that build the event codes, as dgt3000.c: ON/OFF becomes 0xA0 when the
# old state bit is set, and the lever 0xC0 when the new position is 1
ON_OFF_CODE_SHIFT = 2
LEVER_CODE_SHIFT = 7

# Front button bits as picochess names them, not yet checked on a clock
BTN_NAMES = {BTN_BACK: "Back", BTN_MINUS: "Minus", BTN_PLAY_PAUSE: "Play/Pause",
             BTN_PLUS: "Plus", BTN_FORWARD: "Forward"}

# Time frame bytes, one less than the rm[] index. Hours are in the
# low nibble, minutes and seconds are BCD.
TIME_LEFT = 4    # rm[5..7]: hours, minutes, seconds
TIME_RIGHT = 10  # rm[11..13]

# Offsets from TIME_LEFT and TIME_RIGHT
HOURS = 0
MINUTES = 1
SECONDS = 2

NIBBLE_BITS = 4
LOW_NIBBLE_MASK = 0x0F

# Time frame byte with the lever position in bit 0 (rm[19])
TIME_LEVER = 18
TIME_LEVER_MASK = 0x01

# Front buttons pressed since the last release (dgtRx.buttonState)
btn_held = 0

# Last known lever position, 0 or 1, None until the first frame that has it.
lever = None

# String to byte conversion
USB_CMD_DISPLAY = ord("D")

# Icon bits, as DGT_ICON_* in opendgtlib.h
ICON_FLAG = 0x01
ICON_WHITE_KING = 0x02
ICON_BLACK_KING = 0x04
ICON_COLON = 0x08
ICON_DOT = 0x10
ICON_EXTRA_DOT = 0x20  # Left side only

# Checkboxes shown beside the display, for both sides
KING_ICONS = [(ICON_WHITE_KING, "White king"), (ICON_BLACK_KING, "Black king")]

# The other icons are toggles placed around the input cells, as on the LCD in
# the DGT3000 manual
LEFT = 0
RIGHT = 1

FLAG_SYMBOL = "\u2691"
FLAGS = [(LEFT, 0), (RIGHT, 10)]  # (side, cell below the flag)

# For each gap that has icons: the cell before it, the side, then the icons
# from top to bottom. A dot alone sits at the bottom of the gap.
SEPARATORS = [(0, LEFT, [(ICON_COLON, ":"), (ICON_EXTRA_DOT, ".")]),
              (2, LEFT, [(ICON_DOT, ".")]),
              (6, RIGHT, [(ICON_COLON, ":")]),
              (8, RIGHT, [(ICON_DOT, ".")])]

TOGGLE_ON_COLOR = "gray55"

# Beep length in 62.5 ms units, as picochess uses
BEEP_UNITS = 3

LABEL_WIDTH = 32

# Character positions on the DGT3000 display, one input cell each
MAX_SYMBOLS = 11

# Width of an input cell, in characters
CELL_WIDTH = 2
CELL_FONT = ("TkFixedFont", 18)

# Binding tag for pasting into a cell. A tag of its own, since Tk prefers the
# <Key> binding over <<Paste>> when both are on the same one
CELL_PASTE_TAG = "CellPaste"

POPUP_SIZE = "680x480"
LOG_WIDTH = 110  # In characters
LOG_HEIGHT = 15  # In lines
MIN_LOG_LINES = 3  # Still visible in the smallest window

# Commands the clock acknowledges
DGT_CMD_DISPLAY = 0x06
DGT_CMD_END_DISPLAY = 0x07
DGT_CMD_CHANGE_STATE = 0x0B
DGT_CMD_SET_CC = 0x0F

DGT_CMD_NAMES = {
    DGT_CMD_DISPLAY: "Display",
    DGT_CMD_END_DISPLAY: "End display",
    DGT_CMD_CHANGE_STATE: "Change state",
    DGT_CMD_SET_CC: "Set CC",
}

HELP_WRAP_PX = 460  # Longer lines wrap at this width

HELP_TEXT = """\
OpenDGTCom

OpenDGTCom is a simple client for controlling a DGT3000 chess clock.
You can fill in the 11 available symbol slots (together with colons and
dots), set the flags and kings for either player, and get a beep from
the clock. You can also see the bytes the clock sends to the MCU over I2C.

Sending text:
Since the LCD has 11 character positions, most alphanumeric characters
should work, with the exception of some, such as parentheses or '$'.
Lowercase letters are converted to uppercase automatically for clearer text.

Log window
  - TX: What the PC sends to the MCU (text, beep and icons)
  - RX: Frames from the clock, forwarded by the MCU
"""


def help_btn_cmd():

    global help_win
    # Only one Help window: bring the open one to the front
    if help_win is not None and help_win.winfo_exists():
        help_win.lift()
        help_win.focus_set()
        return

    help_win = tk.Toplevel()
    help_win.title("OpenDGTCom Help")
    tk.Label(help_win, text=HELP_TEXT, justify="left",
             wraplength=HELP_WRAP_PX).pack(padx=12, pady=12)


def send_str():

    global ser
    # An empty cell is a blank on the display, so every character stays in place
    rx_str = "".join(cell.get() or " " for cell in cells)

    win_handler = tk.Toplevel()
    win_handler.geometry(POPUP_SIZE)

    win_title = "RX complete!"
    msg = f"{rx_str} has been sent!"

    beep = BEEP_UNITS if beep_var.get() else 0
    left = icon_bits(left_icon_vars)
    right = icon_bits(right_icon_vars)

    ser.write(bytes([USB_CMD_DISPLAY, beep, left, right]) + rx_str.encode("ascii"))
    log_line(f'TX  "{rx_str}"  beep {beep}, icons L {left:02X} R {right:02X}')

    win_handler.title(win_title)
    label_handler = tk.Label(win_handler, text=msg)
    label_handler.pack()


def is_symbol(char):

    # Printable ASCII, space included
    return len(char) == 1 and char.isascii() and char.isprintable()


def focus_cell(index):

    # Stops at the first and last cell
    cell = cells[max(0, min(index, MAX_SYMBOLS - 1))]
    cell.focus_set()
    cell.icursor("end")


def set_cell(index, char):

    # The clock cannot show lower case letters distinctly, so use upper case
    cells[index].delete(0, "end")
    cells[index].insert(0, char.upper())


def cell_key(event, index):

    # "break" keeps Tk from also applying its own editing to the cell
    if event.keysym == "BackSpace":
        # On an empty cell, erase the one before it
        if not cells[index].get() and index > 0:
            index -= 1
        set_cell(index, "")
        focus_cell(index)
    elif event.keysym == "Left":
        focus_cell(index - 1)
    elif event.keysym == "Right":
        focus_cell(index + 1)
    elif is_symbol(event.char):
        # Typing replaces the content and moves on
        set_cell(index, event.char)
        focus_cell(index + 1)
    elif event.char and not event.char.isascii():
        pass  # The clock cannot show it
    else:
        return None  # Tab, Delete, shortcuts
    return "break"


def cell_paste(event):

    # Spread the pasted text over the cells, starting at this one
    try:
        text = event.widget.clipboard_get()
    except tk.TclError:
        return "break"  # Nothing to paste

    index = cells.index(event.widget)
    symbols = [char for char in text if is_symbol(char)][:MAX_SYMBOLS - index]
    for offset, char in enumerate(symbols):
        set_cell(index + offset, char)
    focus_cell(index + len(symbols))
    return "break"


def symbol_cells(parent):

    # One entry per display position, left to right
    entries = []
    for i in range(MAX_SYMBOLS):
        entry = tk.Entry(parent, width=CELL_WIDTH, font=CELL_FONT, justify="center")
        entry.grid(row=1, column=2 * i, padx=1)  # Odd columns: separators
        entry.bind("<Key>", lambda event, index=i: cell_key(event, index))
        entry.bindtags((CELL_PASTE_TAG,) + entry.bindtags())
        # Middle click would put the whole selection in one cell
        entry.bind("<<PasteSelection>>", lambda event: "break")
        entries.append(entry)
    parent.bind_class(CELL_PASTE_TAG, "<<Paste>>", cell_paste)
    return entries


def icon_toggle(parent, symbol):

    # A button that stays pressed while its icon is on
    var = tk.BooleanVar()
    button = tk.Checkbutton(parent, text=symbol, variable=var, indicatoron=False,
                            width=1, padx=2, pady=0, selectcolor=TOGGLE_ON_COLOR)
    return button, var


def display_toggles(parent, side_vars):

    # Adds the flags and separators to the grid of the cells, and their
    # variables to side_vars: ({bit: BooleanVar} left, right)
    for side, cell in FLAGS:
        button, side_vars[side][ICON_FLAG] = icon_toggle(parent, FLAG_SYMBOL)
        button.grid(row=0, column=2 * cell)

    for cell, side, icons in SEPARATORS:
        gap = tk.Frame(parent)
        gap.grid(row=1, column=2 * cell + 1, sticky="s")
        for bit, symbol in icons:
            button, side_vars[side][bit] = icon_toggle(gap, symbol)
            button.pack()


def icon_bits(icon_vars):

    # icon_vars: {bit: BooleanVar}, the first value icon_checkboxes() returns
    bits = 0
    for bit, var in icon_vars.items():
        if var.get():
            bits |= bit
    return bits


def icon_checkboxes(parent, title, icons, first_row):

    # A label, then one checkbox per icon below it. Returns {bit: BooleanVar}
    # and the next free row.
    tk.Label(parent, text=title).grid(row=first_row, column=0, sticky="w")
    icon_vars = {}
    for i, (bit, name) in enumerate(icons):
        var = tk.BooleanVar()
        tk.Checkbutton(parent, text=name, variable=var).grid(row=first_row + 1 + i, column=0, sticky="w")
        icon_vars[bit] = var
    return icon_vars, first_row + 1 + len(icons)


def log_line(line):

    rx_field_handler.configure(state="normal")
    rx_field_handler.insert("end", line + "\n")
    rx_field_handler.see("end")
    rx_field_handler.configure(state="disabled")


def bcd(byte):

    tens = byte >> NIBBLE_BITS
    units = byte & LOW_NIBBLE_MASK
    return tens * 10 + units


def clock_side(frame, start):

    hours = frame[start + HOURS] & LOW_NIBBLE_MASK
    minutes = bcd(frame[start + MINUTES])
    seconds = bcd(frame[start + SECONDS])
    return f"{hours}:{minutes:02}:{seconds:02}"


def frame_label(frame):

    # Frame: source, length, type, ... crc
    msg_type = frame[FRAME_TYPE] if len(frame) > FRAME_TYPE else None

    if msg_type == DGT_MSG_ACK and len(frame) > ACK_STATUS:
        cmd = frame[ACK_CMD]
        name = DGT_CMD_NAMES.get(cmd, "?")
        return f"ACK {cmd:02X} {name}, status {frame[ACK_STATUS]:02X}"
    if msg_type == DGT_MSG_HELLO:
        return "HELLO"
    if msg_type == DGT_MSG_TIME and len(frame) > TIME_RIGHT + SECONDS:
        return f"TIME {clock_side(frame, TIME_LEFT)}  {clock_side(frame, TIME_RIGHT)}"
    if msg_type == DGT_MSG_BUTTON and len(frame) > BTN_OLD:
        return f"BUTTON {frame[BTN_OLD]:02X}>{frame[BTN_NEW]:02X}"

    if msg_type is None:
        return "?"
    return f"TYPE {msg_type:02X}"


def lever_event(position):

    # Report a lever move once, whichever frame shows it first
    global lever

    previous = lever
    lever = position
    if previous is None or previous == position:
        return None

    code = BTN_LEVER | (position << LEVER_CODE_SHIFT)
    return f"LEVER moved, bit now {position} [{code:02X}]"


def button_events(frame):

    global btn_held

    if len(frame) <= BTN_TIME:
        return []

    new = frame[BTN_NEW]
    old = frame[BTN_OLD]
    events = []

    # Front buttons are collected while held and reported on release, so
    # buttons pressed together come out as one event
    btn_held |= new & BTN_FRONT_MASK

    if (new ^ old) & BTN_ON_OFF:
        code = BTN_ON_OFF | ((old & BTN_ON_OFF) << ON_OFF_CODE_SHIFT)
        action = "released" if old & BTN_ON_OFF else "pressed"
        events.append(f"ON/OFF {action} [{code:02X}]")

    lever_moved = lever_event(1 if new & BTN_LEVER else 0)
    if lever_moved:
        events.append(lever_moved)

    if (new & BTN_FRONT_MASK) == 0 and btn_held:
        names = "+".join(name for bit, name in BTN_NAMES.items() if btn_held & bit)
        events.append(f"BUTTON {names}, time {frame[BTN_TIME]} [{btn_held:02X}]")
        btn_held = 0

    return events


def show_frame(frame):

    # Left-justified string
    label = frame_label(frame).ljust(LABEL_WIDTH)
    hex_bytes = frame.hex(" ").upper()
    log_line(f"RX  {label} {hex_bytes}")

    events = []
    if len(frame) > FRAME_TYPE and frame[FRAME_TYPE] == DGT_MSG_BUTTON:
        events = button_events(frame)
    elif len(frame) > TIME_LEVER and frame[FRAME_TYPE] == DGT_MSG_TIME:
        lever_moved = lever_event(frame[TIME_LEVER] & TIME_LEVER_MASK)
        if lever_moved:
            events = [lever_moved]

    for event in events:
        log_line(f"    -> {event}")


def poll_serial():

    # The MCU forwards the clock's frames back to back. The second byte of each
    # one is its length + 1 (the clock counts the I2C address byte, which is not
    # forwarded), so that is how the stream is split.
    waiting = ser.in_waiting
    if waiting:
        rx_buf.extend(ser.read(waiting))

    while len(rx_buf) > FRAME_LENGTH:
        frame_len = rx_buf[FRAME_LENGTH] - ADDRESS_BYTES
        if frame_len < MIN_FRAME_LEN:
            # Cannot be a frame the MCU sent, skip a byte to find the next one
            del rx_buf[0]
            continue
        if len(rx_buf) < frame_len:
            break
        show_frame(bytes(rx_buf[:frame_len]))
        del rx_buf[:frame_len]

    root.after(RX_POLL_MS, poll_serial)


help_win = None

root = tk.Tk()
root.title("OpenDGTCom")

root.columnconfigure(0, weight=1)
root.rowconfigure(0, weight=1)

frm_handle = tk.Frame(root)
frm_handle.grid(sticky="nsew")
# Extra space goes to the column and row of the log, which keeps the buttons and
# options against the right edge
frm_handle.columnconfigure(0, weight=1)
frm_handle.rowconfigure(2, weight=1)

help_btn_handle = tk.Button(frm_handle, text="Help", command=help_btn_cmd)
help_btn_handle.grid(row=0, column=2)
send_btn_handle = tk.Button(frm_handle, text="Send", command=send_str)

send_btn_handle.grid(row=1, column=1)
cell_frm_handle = tk.Frame(frm_handle)
cell_frm_handle.grid(row=1, column=0)
cells = symbol_cells(cell_frm_handle)
focus_cell(0)
rx_field_handler = tk.Text(frm_handle, width=LOG_WIDTH, height=LOG_HEIGHT, state="disabled")
rx_field_handler.grid(row=2, column=0, sticky="nsew")

# Display options, applied with the next Send
opt_frm_handle = tk.Frame(frm_handle)
opt_frm_handle.grid(row=1, column=2, sticky="n")

beep_var = tk.BooleanVar()
tk.Checkbutton(opt_frm_handle, text="Beep", variable=beep_var).grid(row=0, column=0, sticky="w")

left_icon_vars, next_row = icon_checkboxes(opt_frm_handle, "Left", KING_ICONS, 1)
right_icon_vars, _ = icon_checkboxes(opt_frm_handle, "Right", KING_ICONS, next_row)
display_toggles(cell_frm_handle, (left_icon_vars, right_icon_vars))


def set_min_size():

    root.update_idletasks()
    log_spare = rx_field_handler.winfo_reqwidth() - cell_frm_handle.winfo_reqwidth()
    min_width = root.winfo_reqwidth() - max(0, log_spare)
    hidden_lines = LOG_HEIGHT - MIN_LOG_LINES
    line_height = rx_field_handler.winfo_reqheight() // LOG_HEIGHT
    min_height = root.winfo_reqheight() - hidden_lines * line_height
    root.minsize(min_width, min_height)


def main():

    set_min_size()

    # Schedule poll_serial to be called
    # after RX_POLL_MS
    root.after(RX_POLL_MS, poll_serial)
    root.mainloop()


if __name__ == "__main__":
    main()
