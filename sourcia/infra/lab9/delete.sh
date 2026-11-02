source infra/lab9/common.sh
aws ecr delete-repository --repository-name $REPO --force
aws logs delete-log-group --log-group-name $LOG_GROUP
aws ecs delete-cluster --cluster $CLUSTER
aws elbv2 delete-target-group --target-group-arn $(tg_arn)
aws ec2 delete-security-group --group-id $(sg_id $TASK_SG_NAME)
aws ec2 delete-security-group --group-id $(sg_id $ALB_SG_NAME)
aws iam delete-role-policy --role-name $TASK_ROLE --policy-name sourcia-task-permissions
aws iam delete-role --role-name $TASK_ROLE
aws iam detach-role-policy --role-name $EXEC_ROLE --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy
aws iam delete-role --role-name $EXEC_ROLE