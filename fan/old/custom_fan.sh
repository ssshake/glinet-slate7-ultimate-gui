#!/bin/sh

# Find the active cooling or pwm sysfs path
if [ -f /sys/class/thermal/cooling_device0/cur_state ]; then
    FAN_CTL="/sys/class/thermal/cooling_device0/cur_state"
elif [ -f /sys/class/hwmon/hwmon0/pwm1 ]; then
    FAN_CTL="/sys/class/hwmon/hwmon0/pwm1"
else
    echo "Fan control interface not found"
    exit 1
fi

while true; do
    # Read temperature in millidegrees Celsius (e.g., 55000 = 55C)
    RAW_TEMP=$(cat /sys/class/thermal/thermal_zone0/temp)
    TEMP=$((RAW_TEMP / 1000))

    if [ "$TEMP" -lt 48 ]; then
        PWM=0      # Off below 48C
    elif [ "$TEMP" -lt 54 ]; then
        PWM=75     # ~30% speed (whisper quiet)
    elif [ "$TEMP" -lt 60 ]; then
        PWM=130    # ~50% speed
    elif [ "$TEMP" -lt 66 ]; then
        PWM=190    # ~75% speed
    else
        PWM=255    # 100% speed at 66C+
    fi

    echo "$PWM" > "$FAN_CTL"
    sleep 10
done
