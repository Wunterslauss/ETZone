"""Constants for ETZone."""

from homeassistant.const import Platform

DOMAIN = "etzone"
PLATFORMS = [Platform.BINARY_SENSOR, Platform.NUMBER, Platform.SWITCH]

CONF_ETWIST = "etwist_entity"
CONF_ROOMS = "rooms"
CONF_HYSTERESIS = "hysteresis"
CONF_BOOST = "boost"
CONF_MAX_SETPOINT = "max_setpoint"
CONF_DELAY_ON = "delay_on"
CONF_DELAY_OFF = "delay_off"
CONF_MIN_WRITE_INTERVAL = "min_write_interval"
CONF_ADOPT = "adopt_external_changes"

DEFAULT_ADOPT = True  # take over changes made in the tado app / climate card
WRITE_GRACE_SECONDS = 90  # ignore tado state changes this long after our own write

DEFAULT_HYSTERESIS = 0.4  # degrees C
DEFAULT_BOOST = 1.0  # degrees C above the eTwist's measured room temperature
DEFAULT_MAX_SETPOINT = 22.0
DEFAULT_DELAY_ON = 2  # minutes
DEFAULT_DELAY_OFF = 5  # minutes
DEFAULT_MIN_WRITE_INTERVAL = 5  # minutes between eTwist writes (cloud friendly)

DEFAULT_ROOM_TARGET = 19.0
MIN_TARGET = 5.0
MAX_TARGET = 25.0

ETWIST_TOLERANCE = 0.25  # only write the eTwist when it differs this much
ROOM_TOLERANCE = 0.05
PERIODIC_ETWIST_MINUTES = 15
PERIODIC_ROOMS_MINUTES = 30

STORAGE_VERSION = 1
