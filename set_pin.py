"""Establece el PIN FIDO de la Pico conectada, sin mostrarlo ni guardarlo."""
from getpass import getpass

from fido2.ctap2 import Ctap2
from fido2.ctap2.pin import ClientPin
from fido2.hid import CtapHidDevice


def main():
    devices = [
        device for device in CtapHidDevice.list_devices()
        if device.descriptor.vid == 0x2E8A and device.descriptor.pid == 0x10FE
    ]
    if len(devices) != 1:
        raise SystemExit(f"Se esperaba una sola Pico FIDO; se encontraron {len(devices)}")
    info = Ctap2(devices[0]).get_info()
    if info.options.get("clientPin"):
        raise SystemExit("La Pico ya tiene PIN; no se modificó")
    pin = getpass("Nuevo PIN FIDO (mínimo 4 caracteres): ")
    repeat = getpass("Repetí el PIN: ")
    if pin != repeat or len(pin) < 4:
        raise SystemExit("Los PIN no coinciden o son demasiado cortos; no se modificó")
    del repeat
    ClientPin(Ctap2(devices[0])).set_pin(pin)
    del pin
    if not Ctap2(devices[0]).get_info().options.get("clientPin"):
        raise SystemExit("No se pudo verificar que el PIN quedó configurado")
    print("PIN configurado y verificado mediante CTAP2. No se guardó el PIN.")


if __name__ == "__main__":
    main()
