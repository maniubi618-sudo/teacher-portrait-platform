"""非演示环境账号初始化。密码交互输入，不写入参数、日志或明文数据库。"""
import argparse
import getpass
from werkzeug.security import generate_password_hash
from backend.app import create_app
from backend.app.extensions import db
from backend.app.models import User, School, Region, Teacher

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--username",required=True)
    parser.add_argument("--name",required=True)
    parser.add_argument("--role",choices=["admin","researcher","teacher","authority"],required=True)
    parser.add_argument("--school",type=int)
    parser.add_argument("--region")
    parser.add_argument("--teacher",type=int)
    args=parser.parse_args()
    with create_app().app_context():
        if db.session.scalar(db.select(User).where(User.username==args.username)): raise SystemExit("账号已存在")
        if args.school and not db.session.get(School,args.school): raise SystemExit("学校不存在")
        if args.region and not db.session.get(Region,args.region): raise SystemExit("地区不存在")
        if args.role in ("researcher","authority") and not args.region: raise SystemExit("该角色必须绑定地区")
        if args.role=="teacher" and not db.session.get(Teacher,args.teacher or -1): raise SystemExit("教师角色必须绑定有效教师")
        if args.school and args.region: raise SystemExit("学校与地区范围请选择一种")
        password=getpass.getpass("请输入至少8位密码：")
        if len(password)<8: raise SystemExit("密码长度不足")
        if password!=getpass.getpass("再次输入密码："): raise SystemExit("两次密码不一致")
        db.session.add(User(username=args.username,display_name=args.name,role=args.role,school_id=args.school,region_id=args.region,
            teacher_id=args.teacher,password_hash=generate_password_hash(password,method="scrypt")))
        db.session.commit()
        print("账号已创建；密码以scrypt哈希存储")
