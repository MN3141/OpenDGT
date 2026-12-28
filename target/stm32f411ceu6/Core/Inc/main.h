/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : main.h
  * @brief          : Header for main.c file.
  *                   This file contains the common defines of the application.
  ******************************************************************************
  * @attention
  *
  * Copyright (c) 2026 STMicroelectronics.
  * All rights reserved.
  *
  * This software is licensed under terms that can be found in the LICENSE file
  * in the root directory of this software component.
  * If no LICENSE file comes with this software, it is provided AS-IS.
  *
  ******************************************************************************
  */
/* USER CODE END Header */

/* Define to prevent recursive inclusion -------------------------------------*/
#ifndef __MAIN_H
#define __MAIN_H

#ifdef __cplusplus
extern "C" {
#endif

/* Includes ------------------------------------------------------------------*/
#include "stm32f4xx_hal.h"

/* Private includes ----------------------------------------------------------*/
/* USER CODE BEGIN Includes */

/* USER CODE END Includes */

/* Exported types ------------------------------------------------------------*/
/* USER CODE BEGIN ET */
/* Display packet from the PC (OpenDGTCom.py): 'D', beep, left icons, right
   icons, then up to 11 characters of text. Stored with a '\0' after the text. */
#define USB_CMD_DISPLAY 'D'
#define USB_DISPLAY_BEEP 1
#define USB_DISPLAY_LEFT_ICONS 2
#define USB_DISPLAY_RIGHT_ICONS 3
#define USB_DISPLAY_TEXT 4
#define USB_DISPLAY_MAX_LEN (USB_DISPLAY_TEXT + 11)

extern uint8_t usb_buffer[USB_DISPLAY_MAX_LEN + 1];
extern volatile uint8_t usb_text_ready; /* Set when a new packet is in usb_buffer */
/* USER CODE END ET */

/* Exported constants --------------------------------------------------------*/
/* USER CODE BEGIN EC */

/* USER CODE END EC */

/* Exported macro ------------------------------------------------------------*/
/* USER CODE BEGIN EM */

/* USER CODE END EM */

/* Exported functions prototypes ---------------------------------------------*/
void Error_Handler(void);

/* USER CODE BEGIN EFP */

/* USER CODE END EFP */

/* Private defines -----------------------------------------------------------*/

/* USER CODE BEGIN Private defines */
#define LEVER_RIGHT_RUNS 1
#define LEVER_UNKNOWN (-1) /* No lever position seen yet */

/* Time each side starts with */
#define START_TIME_HOURS 0
#define START_TIME_MINUTES 10
#define START_TIME_SECONDS 0

/* Shown on the clock at power-up */
#define STARTUP_TEXT "  OPENDGT"
#define STARTUP_BEEP 0
#define STARTUP_LEFT_ICONS 0
#define STARTUP_RIGHT_ICONS 0

/* USER CODE END Private defines */

#ifdef __cplusplus
}
#endif

#endif /* __MAIN_H */
