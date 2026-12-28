# Regenerating proto files

To regenerate proto files run from this folder:
>> uv run python -m grpc_tools.protoc --python_out=. --grpc_python_out=. qpu.proto -I .

