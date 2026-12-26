# tests organization

## unit
* Each .py file is a module
* Each function or class is its own file in the module. The convention is test_<name> even if this results in non standard naming such as test__private_function or test_Class.
* These test do not use a runner, except runner.isolation()

## integration
* tests that use runner.invoke default to this category even if they are just testing something small since they run through the core of click code.
* If just test a single function or class, then organized the same way as unit.
