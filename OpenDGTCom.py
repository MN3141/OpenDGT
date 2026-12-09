import tkinter as tk
import serial

# Update based on your /dev/ directory
ser = serial.Serial("/dev/ttyACM0", 9600, timeout=1)
ser.reset_input_buffer()

RX_POLL_MS = 20
rx_buf = bytearray()

DGT_MSG_ACK = 0x01
DGT_MSG_HELLO = 0x02
DGT_MSG_TIME = 0x04
DGT_MSG_BUTTON = 0x05

# rm: Received Message (taken from original DGTPi)
BTN_NEW = 3   # rm[4]: button state now
BTN_OLD = 4   # rm[5]: button state before
BTN_TIME = 7  # rm[8]: sent with the release

BTN_FRONT_MASK = 0x1F
BTN_ON_OFF = 0x20
BTN_LEVER = 0x40

# Front button bits as picochess names them, not yet checked on a clock
BTN_NAMES = {0x01: "Back", 0x02: "Minus", 0x04: "Play/Pause", 0x08: "Plus", 0x10: "Forward"}

# Time frame bytes, one less than the rm[] index in dgt3000.c. Hours are in the
# low nibble, minutes and seconds are BCD.
TIME_LEFT = 4    # rm[5..7]: hours, minutes, seconds
TIME_RIGHT = 10  # rm[11..13]

# Time frame byte with the lever position in bit 0 (rm[19])
TIME_LEVER = 18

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

# Checkboxes shown for each side of the display
LEFT_ICONS = [(ICON_FLAG, "Flag"), (ICON_WHITE_KING, "White king"), (ICON_BLACK_KING, "Black king"),
              (ICON_COLON, "Colon"), (ICON_DOT, "Dot"), (ICON_EXTRA_DOT, "Extra dot")]
RIGHT_ICONS = [(ICON_FLAG, "Flag"), (ICON_WHITE_KING, "White king"), (ICON_BLACK_KING, "Black king"),
               (ICON_COLON, "Colon"), (ICON_DOT, "Dot")]

# Beep length in 62.5 ms units, as picochess uses
BEEP_UNITS = 3

DGT_CMD_NAMES = {
    0x06: "Display",
    0x07: "End display",
    0x0B: "Change state",
    0x0F: "Set CC",
}


def help_btn_cmd():

    global _help_win_instances
    if _help_win_instances == 0:
        _help_win_instances = _help_win_instances + 1
        win = tk.Toplevel()
        win.title("OpenDGTCom Help")


def send_str():

    global txt_field_handler
    global ser
    dgt3000_max_symbols = 11

    rx_str = txt_field_handler.get("1.0", "end-1c")
    str_len = len(rx_str)

    win_handler = tk.Toplevel()
    win_handler.geometry("680x480")

    if str_len > dgt3000_max_symbols:
        win_title = "TX Error!"
        msg = f"Please use less than {dgt3000_max_symbols} symbols! Currently you are trying to send {str_len} symbols."
    else:
        win_title = "RX complete!"
        msg = f"{rx_str} has been sent!"

        beep = BEEP_UNITS if beep_var.get() else 0
        left = icon_bits(left_icon_vars)
        right = icon_bits(right_icon_vars)

        ser.write(bytes([USB_CMD_DISPLAY, beep, left, right]) + rx_str.encode("utf-8"))
        log_line(f'TX  "{rx_str}"  beep {beep}, icons L {left:02X} R {right:02X}')

    win_handler.title(win_title)
    label_handler = tk.Label(win_handler, text=msg)
    label_handler.pack()


def icon_bits(icon_vars):

    # icon_vars: {bit: BooleanVar}, as icon_checkboxes() returns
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

    return (byte >> 4) * 10 + (byte & 0x0F)


def clock_side(frame, start):

    # As dgt3000GetTime(): hours, then BCD minutes and seconds
    hours = frame[start] & 0x0F
    return f"{hours}:{bcd(frame[start + 1]):02}:{bcd(frame[start + 2]):02}"


def frame_label(frame):

    # Frame: source, length, type, ... crc
    msg_type = frame[2] if len(frame) > 2 else None

    if msg_type == DGT_MSG_ACK and len(frame) >= 5:
        cmd = frame[3]
        name = DGT_CMD_NAMES.get(cmd, "?")
        return f"ACK {cmd:02X} {name}, status {frame[4]:02X}"
    if msg_type == DGT_MSG_HELLO:
        return "HELLO"
    if msg_type == DGT_MSG_TIME and len(frame) > TIME_RIGHT + 2:
        return f"TIME {clock_side(frame, TIME_LEFT)}  {clock_side(frame, TIME_RIGHT)}"
    if msg_type == DGT_MSG_BUTTON and len(frame) > BTN_OLD:
        return f"BUTTON {frame[BTN_OLD]:02X}>{frame[BTN_NEW]:02X}"

    if msg_type is None:
        return "?"
    return f"TYPE {msg_type:02X}"


def lever_event(position):

    # Report a lever move once, whichever frame shows it first
    global lever

    moved = lever is not None and position != lever
    lever = position
    if not moved:
        return None
    code = BTN_LEVER | (position << 7)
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
        code = BTN_ON_OFF | ((old & BTN_ON_OFF) << 2)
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

    log_line(f"RX  {frame_label(frame):<32} {frame.hex(' ').upper()}")

    events = []
    if len(frame) > 2 and frame[2] == DGT_MSG_BUTTON:
        events = button_events(frame)
    elif len(frame) > TIME_LEVER and frame[2] == DGT_MSG_TIME:
        lever_moved = lever_event(frame[TIME_LEVER] & 1)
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

    while len(rx_buf) >= 2:
        frame_len = rx_buf[1] - 1
        if frame_len < 2:
            # Cannot be a frame the MCU sent, skip a byte to find the next one
            del rx_buf[0]
            continue
        if len(rx_buf) < frame_len:
            break
        show_frame(bytes(rx_buf[:frame_len]))
        del rx_buf[:frame_len]

    root.after(RX_POLL_MS, poll_serial)


_help_win_instances = 0

root = tk.Tk()
root.title("OpenDGTCom")

frm_handle = tk.Frame(root)
frm_handle.grid()

help_btn_handle = tk.Button(frm_handle, text="Help", command=help_btn_cmd)
help_btn_handle.grid(row=0, column=2)
send_btn_handle = tk.Button(frm_handle, text="Send", command=send_str)

send_btn_handle.grid(row=1, column=1)
txt_field_handler = tk.Text(frm_handle)
txt_field_handler.grid(row=1, column=0)
rx_field_handler = tk.Text(frm_handle, width=110, height=15, state="disabled")
rx_field_handler.grid(row=2, column=0)

# Display options, applied with the next Send
opt_frm_handle = tk.Frame(frm_handle)
opt_frm_handle.grid(row=1, column=2, sticky="n")

beep_var = tk.BooleanVar()
tk.Checkbutton(opt_frm_handle, text="Beep", variable=beep_var).grid(row=0, column=0, sticky="w")

left_icon_vars, next_row = icon_checkboxes(opt_frm_handle, "Left", LEFT_ICONS, 1)
right_icon_vars, _ = icon_checkboxes(opt_frm_handle, "Right", RIGHT_ICONS, next_row)


def main():

    root.after(RX_POLL_MS, poll_serial)
    root.mainloop()


if __name__ == "__main__":
    main()
