from flask import render_template, flash, url_for, redirect, request
from typing import List
from sqlalchemy import or_
from core.MiscellaneousItemList import bp
from core.MiscellaneousItemList.models import MiscellaneousGroup, MiscellaneousItem
from core.ItemListing.models import Item
from core.config import validMiscGroupTypes
from core.utils import getTermFilters

@bp.route("/", methods=["GET", "POST"])
def Index():
    items = None
    if request.method == 'POST':
        search = request.form['search']
        if not search: 
            flash("Try entering a query!")
        conditions = []
        
        conditions += getTermFilters(search, MiscellaneousItem) # type: ignore
            
        items = MiscellaneousItem.query.where(*conditions).order_by(MiscellaneousItem.ItemOrder).all()
        if not items:
            items = None
            flash("No results found!")
    return render_template("MiscellaneousItemList/public/index.html", Items = items)

@bp.route('/rawmiscitem/<itemID>')
def rawMiscitem(itemID):
    try:
        item = MiscellaneousItem.query.filter_by(id = itemID).first() # type: ignore
    except:
        flash("Item not found.")
        return redirect(url_for("all"))
    return render_template("MiscellaneousItemList/public/singleItemRaw.html", item = item)


@bp.route('/group/<groupTag>')
def SingleGroup(groupTag):
    try:
        group = MiscellaneousGroup.query.filter_by(URLTag = groupTag).first()
        if not group:
            flash("Group not found.")
            return redirect('/groups')
        parentItems = Item.query.filter(or_(
            Item.ConnectedItems == group.id,
            Item.ConnectedItemsSecondary == group.id,
            Item.ConnectedItemsTertiary == group.id,
            Item.ConnectedItemsQuaternary == group.id,
        )).all()
        items = MiscellaneousItem.query.filter_by(GroupID = group.id).order_by(MiscellaneousItem.ItemOrder)
        if not items:
            flash("No items found in group.")
            return redirect('/groups')
    except:
        flash("Something went wrong.")
        return redirect('/groups')

    return render_template("MiscellaneousItemList/public/group.html", Items = items, Group = group, ParentItems = parentItems)

@bp.route('/groups')
def GroupList():
    groups: List[MiscellaneousGroup] = MiscellaneousGroup.query.order_by(MiscellaneousGroup.GroupOrder).all()
    groupList = {
        "" : []
        }
    for groupType in validMiscGroupTypes:
        groupList[groupType] = []
    for group in groups:
        for key in groupList.keys():
            if group.GroupType == key:
                groupList[key].append(group)
    for key in list(groupList.keys()):
        if len(groupList[key]) == 0:
            del groupList[key]
    return render_template("MiscellaneousItemList/public/groups.html", SortedGroups = groupList)
