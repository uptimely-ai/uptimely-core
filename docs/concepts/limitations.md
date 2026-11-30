# Limitations

## Python for programming

Currently Uptimely Core is written in Python, and it supports only Python functions. However, the spec function templates are generic declarations, and we are looking for opportunities to support multiple programming laguages.

## Single process work

Uptimely engine must run in a single process.

Even though, that processing could be submitted as a job to a data platform. The workflow still benefits from Uptimely's declarative source of truth, build, automated test, structural validations and explorer app.

We are considering worker based model or using separate deployment targets to avoid making Uptimely Core an execution framework.
