/**
 * Owner-side Drive cleanup for sources that the publisher has verified public.
 * No OAuth token or account detail is sent to GitHub Actions.
 *
 * Add the two IDs as Script Properties before running installTrigger():
 * SPREADSHEET_ID and INBOX_FOLDER_ID.
 */
function installTrigger() {
  const properties = PropertiesService.getScriptProperties();
  if (!properties.getProperty('SPREADSHEET_ID') || !properties.getProperty('INBOX_FOLDER_ID')) {
    throw new Error('Set SPREADSHEET_ID and INBOX_FOLDER_ID in Project Settings first.');
  }
  ScriptApp.getProjectTriggers()
    .filter(trigger => trigger.getHandlerFunction() === 'deleteConfirmedSources')
    .forEach(trigger => ScriptApp.deleteTrigger(trigger));
  ScriptApp.newTrigger('deleteConfirmedSources').timeBased().everyMinutes(15).create();
  deleteConfirmedSources();
}

function deleteConfirmedSources() {
  const properties = PropertiesService.getScriptProperties();
  const spreadsheetId = properties.getProperty('SPREADSHEET_ID');
  const inboxFolderId = properties.getProperty('INBOX_FOLDER_ID');
  if (!spreadsheetId || !inboxFolderId) throw new Error('Required Script Properties are missing.');

  const sheet = SpreadsheetApp.openById(spreadsheetId).getSheetByName('Media Inbox');
  if (!sheet || sheet.getLastRow() < 2) return;
  const values = sheet.getRange(1, 1, sheet.getLastRow(), 9).getDisplayValues();
  const headers = values[0];
  const fileIdColumn = headers.indexOf('Drive File ID');
  const statusColumn = headers.indexOf('Status');
  const updatedColumn = headers.indexOf('Updated (IST)');
  const errorColumn = headers.indexOf('Error Stage');
  if ([fileIdColumn, statusColumn, updatedColumn, errorColumn].some(index => index < 0)) {
    throw new Error('Media Inbox columns do not match the installed schema.');
  }

  const owner = String(Session.getEffectiveUser().getEmail() || '').toLowerCase();
  for (let rowIndex = 1; rowIndex < values.length; rowIndex++) {
    const row = values[rowIndex];
    if (row[statusColumn] !== 'DELETE_REQUESTED') continue;
    const fileId = row[fileIdColumn];
    if (!fileId) {
      setStatus(sheet, rowIndex + 1, statusColumn, updatedColumn, errorColumn, 'DELETE_FAILED', 'missing file reference');
      continue;
    }
    try {
      const file = Drive.Files.get(fileId, {fields: 'id,mimeType,parents,owners,trashed'});
      const parents = file.parents || [];
      const owners = file.owners || [];
      const ownedByCurrentUser = owner && owners.some(item => String(item.emailAddress || '').toLowerCase() === owner);
      if (!ownedByCurrentUser || !String(file.mimeType || '').startsWith('video/') || !parents.includes(inboxFolderId)) {
        setStatus(sheet, rowIndex + 1, statusColumn, updatedColumn, errorColumn, 'DELETE_FAILED', 'ownership, folder, or video check failed');
        continue;
      }
      Drive.Files.delete(fileId);
      setStatus(sheet, rowIndex + 1, statusColumn, updatedColumn, errorColumn, 'SOURCE_DELETED', '');
    } catch (error) {
      // If the delete succeeded but the response was lost, verify absence before retrying.
      try {
        Drive.Files.get(fileId, {fields: 'id'});
        setStatus(sheet, rowIndex + 1, statusColumn, updatedColumn, errorColumn, 'DELETE_FAILED', 'Drive API operation needs review');
      } catch (verifyError) {
        if (String(verifyError).indexOf('404') >= 0 || String(verifyError).indexOf('notFound') >= 0) {
          setStatus(sheet, rowIndex + 1, statusColumn, updatedColumn, errorColumn, 'SOURCE_DELETED', '');
        } else {
          setStatus(sheet, rowIndex + 1, statusColumn, updatedColumn, errorColumn, 'DELETE_FAILED', 'Drive API operation needs review');
        }
      }
    }
  }
}

function setStatus(sheet, row, statusColumn, updatedColumn, errorColumn, status, message) {
  sheet.getRange(row, statusColumn + 1).setValue(status);
  sheet.getRange(row, updatedColumn + 1).setValue(
    Utilities.formatDate(new Date(), 'Asia/Kolkata', 'yyyy-MM-dd HH:mm:ss z')
  );
  sheet.getRange(row, errorColumn + 1).setValue(message);
}

