from flask import render_template, redirect, url_for, request, flash, current_app, send_file
from werkzeug.security import generate_password_hash
from flask_login import current_user
from json import loads, dumps
from typing import Dict
from sys import platform
from pathlib import Path
from contextlib import closing
from tempfile import TemporaryDirectory, TemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED
import os
import sqlite3

from core.Configuration.models import User, Logs, Queue
from core.extensions import db
from core.Configuration.decorators import permission_level_required, has_permission, admin_api_permission
from core.Configuration.models import uploadLog
from core.utils import randomCode
from core.permissions import RegisteredPermissions
from core.Configuration import bp
from atn import apiKey

@bp.route('/admin/download-backup')
@permission_level_required(90)
def DownloadBackup():
    static_folder = Path(current_app.static_folder)
    database_path = Path(db.engine.url.database)
    archive = TemporaryFile()

    try:
        with TemporaryDirectory() as temporary_directory:
            database_backup = Path(temporary_directory) / 'database.db'
            with closing(sqlite3.connect(database_path)) as source, closing(sqlite3.connect(database_backup)) as destination:
                source.backup(destination)

            with ZipFile(archive, 'w', ZIP_DEFLATED) as backup_zip:
                backup_zip.write(static_folder, 'static/')
                for root, directories, files in os.walk(static_folder):
                    root_path = Path(root)
                    for directory in directories:
                        directory_path = root_path / directory
                        backup_zip.write(directory_path, Path('static') / directory_path.relative_to(static_folder))
                    for filename in files:
                        file_path = root_path / filename
                        backup_zip.write(file_path, Path('static') / file_path.relative_to(static_folder))
                backup_zip.write(database_backup, 'database.db')

        archive.seek(0)
        response = send_file(archive, mimetype='application/zip', as_attachment=True, download_name='site-backup.zip')
        response.headers['Cache-Control'] = 'no-store'
        return response
    except Exception:
        archive.close()
        raise

@bp.route('/admin/resetpass/<userID>', methods=["GET"])
@permission_level_required(90)
def ForceResetPass(userID):
    user: User | None = User.query.filter(User.id == userID).first()
    if not user:
        flash("User does not exist, try again when you're not incompetent.")
        return redirect(url_for('Configuration.ManageUsers'))
    
    if current_user.permissions > user.permissions:
        randomPass = randomCode(30)
        
        user.password = generate_password_hash(randomPass, method='pbkdf2:sha256') # type: ignore
        db.session.commit()
        uploadLog(current_user, "User", "Forced a password reset.", user.id)
        flash(f"{user.username}'s password was force reset. New Password: <code>{randomPass}</code>", "info")
        return redirect(url_for('Configuration.ManageUsers'))
    else:
        flash("You can only force a password reset on people with permissions lower than your own.")
        return redirect(url_for('Configuration.ManageUsers'))

@bp.route('/admin/manageusers')
@permission_level_required(90)
def ManageUsers():
    users = User.query.order_by(User.id).all()
    
    return render_template('Configuration/admin/manageusers.html', users=users)

@bp.route('/admin/manageuser/<userID>', methods=["GET"])
@permission_level_required(90)
def ManageUser(userID: int):
    
    user: User | None = User.query.filter(User.id == userID).first()
    if not user:
        flash("User does not exist, try again when you're not incompetent.")
        return redirect(url_for('Configuration.ManageUsers'))
    
    if current_user.permissions < user.permissions:
        flash("You can only modify permissions of those with the same level, or less than yourself.")
        return redirect(url_for('Configuration.ManageUsers'))
    user.set_image_link()
    return render_template('Configuration/admin/manageuser.html', user=user, registeredPerms = RegisteredPermissions, currentNodes = user.get_permissions())

@bp.route('/admin/manageuser/<userID>', methods=["POST"])
@permission_level_required(90)
def ManageUser_POST(userID: int):
    user: User | None = User.query.filter(User.id == userID).first()
    
    if not isinstance(user, User):
        flash("User does not exist, try again when you're not incompetent.")
        return redirect(url_for('Configuration.ManageUsers'))
    
    if current_user.permissions < user.permissions:
        flash("You may only modify permissions for those with a lower access level than yourself.")
        return redirect(url_for('Configuration.ManageUsers'))
    
    niceRequest = request.form.to_dict()
    
    match niceRequest["WhichAction"]:
        case "GeneralInfo":
            if user.username != niceRequest["Username"]:
                requestedUsername = User.query.filter(User.username == niceRequest["Username"]).all()
                if len(requestedUsername) > 0:
                    flash("Cannot have the same username as another user.")
                else:
                    user.username = niceRequest["Username"]
            user.staffRole = niceRequest["StaffRole"]
            user.maintainerStatus = niceRequest["MaintainerRole"]
            if current_user.username != user.username:
                user.permissions = int(niceRequest["GeneralPermLevel"])
            user.bio = niceRequest["Bio"]
        case "Permissions":
            currentPermissionNodes: Dict[str, bool] = user.get_permissions()
            for key in currentPermissionNodes:
                if key in niceRequest:
                    currentPermissionNodes[key] = True
                else:
                    currentPermissionNodes[key] = False
            user.permissionNodes = dumps(currentPermissionNodes)
        case "RevokePicture":
            user.hasProfileImage = "https://vzge.me/head/256/X-Steve"
        case "AllowPicture":
            user.set_image_link(True)
        case "RevokeAPI":
            user.disableToken()
        case "CreateAPIKey":
            user.reenableToken()
        case _:
            flash("Form not dectected.")
    db.session.commit()
    
    return redirect(url_for("Configuration.ManageUser", userID = user.id))

@bp.route('/admin/logs/<logType>')
@permission_level_required(90)
def viewLogs(logType):
    validTypes = ["All", "Item", "Crate", "Set", "User", "Group", "Misc Item", "Art"]
    if logType in validTypes:
        if logType == "All":
            logs = Logs.query.order_by(Logs.id.desc()).all()
        else:
            logs = Logs.query.filter(Logs.Type == logType).order_by(Logs.id.desc()).all()
        return render_template("Configuration/admin/viewLogs.html", logList = logs, logType = logType)
    
    else:
        flash("Please select a valid log type.")
        return redirect(url_for("_Shared.Index"))


@bp.route('/admin/addtoqueue', methods=["POST"])
@admin_api_permission(90)
def AddToQueue():
    form = request.form.to_dict()
    newQueueItem = Queue(ItemData = form.get("json"), Extension = form.get("extension").replace(".", "")) # type: ignore
    db.session.add(newQueueItem)
    db.session.commit()
    if 'image' in request.files:
        file = request.files['image']
        if file.filename == '':
            flash('No selected file')
            return redirect(request.url)
        
        if file and file.filename:
            filename =  f"{newQueueItem.id}{form.get("extension")}"
            if filename:
                if platform == "win32":
                    loc = f"core/_Shared/static/images/Queue/"
                else:
                    loc = f"/home/blossomcraft/MysticMC/core/_Shared/static/images/Queue/"
                
                db.session.commit()
                file.save(os.path.join(loc, filename))
    return "True"

@bp.route("/admin/viewqueue")
@has_permission("view_queue")
def ViewQueue():
    queue = Queue.query.all()
    return render_template("Configuration/admin/viewQueue.html", queue=queue)

@bp.route("/admin/deleteFromQueue/<queueID>")
@has_permission("view_queue")
def DeleteFromQueue(queueID):
    item: Queue | None = Queue.query.filter(Queue.id == queueID).first()
    if isinstance(item, Queue):
        if platform == "win32":
            loc = Path(f"core/_Shared/static/images/Queue/{item.id}.{item.Extension}")
        else:
            loc = Path(f"/home/blossomcraft/MysticMC/core/_Shared/static/images/Queue/{item.id}.{item.Extension}")
        loc.unlink(missing_ok=True)
        db.session.delete(item)
        db.session.commit()
        flash("Item deleted from Queue.")
    else:
        flash("Item does not exist in Queue.")
    return redirect(url_for("Configuration.ViewQueue"))
