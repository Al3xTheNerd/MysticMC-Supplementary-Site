from flask import render_template, request
import git

from core.Votes import bp
from core.Votes.models import Votes

@bp.route('/')
def Index():
    rawVoteCounts = Votes.query.filter(Votes.ServerName.in_(["Arcane", "Cosmic", "Elysium"])).order_by(Votes.Amount.desc()).first()
    return render_template("Votes/index.html", voteData = rawVoteCounts)
