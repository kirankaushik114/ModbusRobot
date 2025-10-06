# ModbusRobot

A **Robot Framework**–based Modbus automation suite using **PyModbus**.

## Features
- Runs a Modbus TCP server locally.
- Modbus client reads/writes coils and registers.
- Separate Robot tests for each operation.
- Integrated CI/CD using GitHub Actions.

## Run Locally
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
robot -d logs tests/modbus_automation.robot
