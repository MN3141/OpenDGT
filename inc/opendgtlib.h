#ifndef OPENDGTLIB_H
#define OPENDGTLIB_H

#include <stdint.h>

/* Hardware agnostic DGT3000 driver. The target provides the functions in
 * opendgtlib_port.h, and passes each frame its I2C slave receives to
 * DGT3000_OnFrameReceived(): the clock answers every command with a frame sent
 * to DGT_OWN_ADDR7 or broadcast (general call). */

#define DGT_OWN_ADDR7 0x10 /* The slave I2C must listen on this address */

/* Same meaning as the dgtpi return codes */
#define DGT_OK 0
#define DGT_ERR_NEGATIVE_ACK -1 /* Clock answered, but refused the command */
#define DGT_ERR_I2C -2          /* Bus stuck or timed out */
#define DGT_ERR_RETRY -3        /* Collision, or no ack received */
#define DGT_ERR_CLOCK_OFF -7    /* Address not acked, clock probably off */
#define DGT_ERR_INVALID_ARG -8  /* Not in dgtpi: argument out of range, nothing sent */

#define DGT_DISPLAY_CHARS 11

/* Icons and dots for the left_dots and right_dots */
#define DGT_ICON_NONE 0x00
#define DGT_ICON_FLAG 0x01
#define DGT_ICON_WHITE_KING 0x02
#define DGT_ICON_BLACK_KING 0x04
#define DGT_ICON_COLON 0x08
#define DGT_ICON_DOT 0x10
#define DGT_ICON_EXTRA_DOT 0x20 /* Left side only */

/* The beep argument is a duration in units of 62.5 ms, 0 for none.
   DGT_BEEP_MS() converts milliseconds, rounding down. */
#define DGT_BEEP_MAX 48 /* 3 s */
#define DGT_BEEP_MS(ms) ((uint8_t)(((ms) * 2) / 125))

/* Run mode of one side of the clock */
typedef enum
{
  DGT_RUN_STOP = 0,
  DGT_RUN_DOWN = 1, /* Counts down */
  DGT_RUN_UP = 2    /* Counts up */
} dgt_run_t;

typedef struct
{
  uint8_t hours;
  uint8_t minutes;
  uint8_t seconds;
} dgt_side_time_t;

/* What the clock last reported in its time and button frames */
typedef struct
{
  dgt_side_time_t left;
  dgt_side_time_t right;
  uint8_t lever; /* 0 or 1, which side is which still to be checked */
} dgt_clock_state_t;

/* Call when a frame received on the slave I2C ends (stop condition), with the
   bytes after the address byte. Safe to call from interrupt context. */
void DGT3000_OnFrameReceived(const uint8_t *frame, uint16_t len);

void DGT3000_WakeClock(void);

/* Get the clock into mode 25, switching to central control if needed. */
int DGT3000_Configure(void);

/* Clear the display, then show text (up to 11 characters, padded with spaces).
   beep is clamped to DGT_BEEP_MAX, icon bits a side does not have are dropped. */
int DGT3000_Display(const char *text, uint8_t beep, uint8_t left_dots, uint8_t right_dots);

/* Set the time of both sides (hours 0-9, minutes and seconds 0-59) and start
   or stop each one. The clock must be in mode 25, see DGT3000_Configure(). */
int DGT3000_SetNRun(dgt_run_t left_run, uint8_t left_hours, uint8_t left_minutes, uint8_t left_seconds,
                    dgt_run_t right_run, uint8_t right_hours, uint8_t right_minutes, uint8_t right_seconds);

/* Change the run modes, keeping the times the clock last reported.
   DGT_ERR_RETRY if no time frame has been received yet. */
int DGT3000_Run(dgt_run_t left_run, dgt_run_t right_run);

/* Copy the latest times and lever position. Returns 0 if no time frame has
   been received yet, 1 otherwise. Not for interrupt context. */
int DGT3000_GetState(dgt_clock_state_t *state);

/* Single attempts, without retries */
int DGT3000_EndDisplay(void);
int DGT3000_SetDisplay(const char *text, uint8_t beep, uint8_t left_dots, uint8_t right_dots);
int DGT3000_SetMode25(void);
int DGT3000_SetCCMode(void);

#endif /* OPENDGTLIB_H */
