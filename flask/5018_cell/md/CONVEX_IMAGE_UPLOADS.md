# Convex Image Uploads

## Upload

Use the image button beside **Settings** to open the upload dialog. Choose one or more images, or drag and drop them into the drop area. Files upload to the shared Convex storage deployment.

After an upload finishes, the dialog immediately displays a preview, filename, and copyable link for each new image. Paste a link into a cell and use the F3 image button to add image markdown and optional dimensions. See [Image Markdown](IMAGE_MARKDOWN.md).

You can also copy an image to the clipboard and press **Ctrl+V** (or **Cmd+V** on macOS) while editing a cell. The app uploads the clipboard image to Convex, records it in history, and inserts its URL at the paste caret. Regular text paste is unchanged.

## History and deletion

Older uploads are not loaded automatically. Press **History** to load the saved image list; press **Refresh** to reload it. History entries include the filename, file size, upload time, image link, and **Copy link** and **Delete** actions. Deleting an item removes both its history record and its file from Convex storage, so existing links to that file stop working.

Only uploads made after upload history was added are listed. Files uploaded before that change do not have image history records.

## App integration

This Flask app uses browser `fetch` to call the shared Convex HTTP API. The Chrome extension guide's `chrome.storage` and service worker code is not used here. The app adds its own `cellImageUploads` table and list/delete functions; the existing extension backup table and functions remain unchanged.
