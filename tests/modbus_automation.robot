*** Settings ***
Library           Collections
Library           ../libs/ModbusLibrary.py
Suite Setup       Start Server And Connect Client
Suite Teardown    Stop Server

*** Test Cases ***

01 Modbus Connection
    ${ok}=    Connect To Modbus
    Should Be True    ${ok}

02 Read Discrete Inputs
    ${inputs}=    Read Discrete Inputs    0    2
    Log To Console    Discrete Inputs: ${inputs}
    ${subset}=    Get Slice From List    ${inputs}    0    2
    Should Be Equal As Strings    ${subset}    [False, False]

03 Write And Read Coils
    ${ok}=    Write Coil    0    ${True}
    Should Be True    ${ok}
    Sleep    0.5s
    ${coils}=    Read Coils    0    2
    Log To Console    Coils: ${coils}
    ${first}=    Set Variable    ${coils[0]}
    Should Be True    ${first}

04 Write Holding Registers
    ${ok}=    Write Holding Registers    0    [111, 222]
    Should Be True    ${ok}

05 Read Holding Registers
    ${regs}=    Read Holding Registers    0    2
    Log To Console    Holding Registers: ${regs}
    ${r1}=    Set Variable    ${regs[0]}
    ${r2}=    Set Variable    ${regs[1]}
    Should Be Equal As Integers    ${r1}    111
    Should Be Equal As Integers    ${r2}    222

06 Read Input Registers
    Sleep    3s
    Log To Console    Setting input register values...
    Set Server Values    input_registers    0    [333, 444]
    Sleep    1s
    ${iregs}=    Read Input Registers    0    2
    Log To Console    Input Registers: ${iregs}
    ${i1}=    Set Variable    ${iregs[0]}
    ${i2}=    Set Variable    ${iregs[1]}
    Should Be Equal As Integers    ${i1}    333
    Should Be Equal As Integers    ${i2}    444
