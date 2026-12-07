# Data Lakes

Data Lakes provide a cloud storage solution integrated into Griptape Cloud. Comprised of Bucket and Asset resources, Data Lakes can be accessed using Griptape with the [GriptapeCloudFileManagerDriver](https://github.com/griptape-ai/griptape/blob/main/griptape/drivers/file_manager/griptape_cloud_file_manager_driver.py).

## Buckets

Create a Bucket with the [API](../api/api-reference.md): `POST /api/buckets` with the Bucket's `name`.

## Assets

Create an Asset in a Bucket with `PUT /api/buckets/{bucket_id}/assets` and the Asset's `name`. To upload a file's contents, request an upload URL with `POST /api/buckets/{bucket_id}/asset-urls/{name}` and `"operation": "PUT"`, then `PUT` the file to the returned `url` with the returned `headers`. The GriptapeCloudFileManagerDriver does both steps when it saves a file. A folder is an Asset whose name ends in `/`.

### Asset Aliases

A combination of an Asset's Bucket ID and Name, this field is a unique identifier for an Asset. Formatted as `<bucket_id>/<asset_name>`.

### Asset Paths

A Data Lake path that can be used as a prefix filter for Assets inside of a Bucket. Ex: Asset Path `foo/` encompasses both `foo/bar.txt` and `foo/baz.txt`.
