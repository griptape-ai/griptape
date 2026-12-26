# Data Lakes

Data Lakes provide a cloud storage solution integrated into Griptape Cloud. Comprised of Bucket and Asset resources, Data Lakes can be accessed using Griptape with the [GriptapeCloudFileManagerDriver](https://github.com/griptape-ai/griptape/blob/main/griptape/drivers/file_manager/griptape_cloud_file_manager_driver.py).

## Buckets

Create a Bucket with the [API](../api/api-reference.md): `POST /api/buckets` with the Bucket's `name`.

## Assets

Create an Asset in a Bucket with `PUT /api/buckets/{bucket_id}/assets` and the Asset's `name`. To upload a file's contents, request an upload URL with `POST /api/buckets/{bucket_id}/asset-urls/{name}` and `"operation": "PUT"`, then `PUT` the file to the returned `url` with the returned `headers`. The GriptapeCloudFileManagerDriver does both steps when it saves a file. A folder is an Asset whose name ends in `/`.

### Asset Aliases

An Asset alias identifies a file across Buckets. For example, a file named `reports/summary.txt` in Bucket `<bucket_id>` has the alias `<bucket_id>/reports/summary.txt`.

The [Griptape Cloud File Manager Driver](../../griptape-framework/drivers/file-manager-drivers.md#griptape-cloud) selects the Bucket when you create the driver. Set `GT_CLOUD_API_KEY` and `GT_CLOUD_BUCKET_ID` in your environment. To read the example file as text, pass the path relative to the driver's working directory:

```python
from griptape.drivers.file_manager.griptape_cloud import GriptapeCloudFileManagerDriver

driver = GriptapeCloudFileManagerDriver(workdir="/reports", encoding="utf-8")
summary = driver.load_file("summary.txt")
print(summary.value)
```

### Asset Paths

A Data Lake path that can be used as a prefix filter for Assets inside of a Bucket. Ex: Asset Path `foo/` encompasses both `foo/bar.txt` and `foo/baz.txt`.
